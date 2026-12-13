"""One finite subscription to the experimental SDK replay service on IPv4 loopback."""

from concurrent.futures import ThreadPoolExecutor
import math
import re

from fidetype.collector.config import ConfigError
from fidetype.collector.receivers import STATUS, Receiver, status


def validate_endpoint(endpoint: str) -> None:
    """Accept only the numeric authority printed by sdk/grpc/replay.py."""
    if not isinstance(endpoint, str) or not re.fullmatch(r"127\.0\.0\.1:[1-9][0-9]{0,4}", endpoint):
        raise ConfigError("grpc endpoint must be 127.0.0.1:<port>")
    if int(endpoint.split(":")[1]) > 65535:
        raise ConfigError("grpc port must be at most 65535")


def _value(field, value, options):
    if field.message_type is not None:
        return _object(value, options)
    if field.enum_type is not None:
        item = field.enum_type.values_by_number.get(value)
        if item is None or not item.GetOptions().HasExtension(options.json_value):
            raise ValueError("unmapped NTS enum")
        return item.GetOptions().Extensions[options.json_value]
    if isinstance(value, float) and not math.isfinite(value):
        encoding = field.GetOptions().Extensions[options.null_binary]
        if (encoding == "neg_inf" and value == -math.inf) or (encoding == "nan" and math.isnan(value)):
            return None
        raise ValueError("unrepresentable NTS number")
    if isinstance(value, int) and abs(value) >= 2**53:
        raise ValueError("integer outside the NTS JSON range")
    return value


def _object(message, options):
    from google.protobuf.json_format import MessageToDict

    if message.DESCRIPTOR.full_name == "google.protobuf.Struct":
        return MessageToDict(message)
    result = {}
    extensions = {}
    present = dict(message.ListFields())
    for field in message.DESCRIPTOR.fields:
        flags = field.GetOptions().Extensions
        if field not in present:
            if not flags[options.json_required]:
                continue
            if field.has_presence:
                if not flags[options.json_nullable]:
                    raise ValueError("missing required NTS field")
                result[field.name] = None
                continue
        value = getattr(message, field.name)
        if field.is_repeated:
            value = [_value(field, v, options) for v in value]
        else:
            value = _value(field, value, options)
        if field.name == "ext":
            extensions = value
        elif flags[options.json_inline]:
            result.update(value)
        else:
            result[field.name] = value
    if extensions:
        # Include absent typed keys in this JSON object. Inline wrappers contribute
        # their members, and only an event has a synthetic type discriminator.
        reserved = {"type"} if message.DESCRIPTOR.GetOptions().HasExtension(options.json_type) else set()
        for field in message.DESCRIPTOR.fields:
            if not field.GetOptions().Extensions[options.json_inline]:
                reserved.add(field.name)
            elif field.name != "ext":
                reserved.update(field.message_type.fields_by_name)
        if extensions.keys() & reserved:
            raise ValueError("extension shadows a typed NTS field")
    return result | extensions


def _event(envelope):
    from neuraltextstream.v1 import options_pb2

    kind = envelope.WhichOneof("body")
    if kind is None:
        raise ValueError("missing NTS event body")
    body = getattr(envelope, kind)
    if kind == "unknown":
        kind = body.type
        row = _object(body.body, options_pb2)
        if not kind or kind in envelope.DESCRIPTOR.fields_by_name or kind == STATUS or "type" in row:
            raise ValueError("invalid extension event type")
    else:
        row = _object(body, options_pb2)
    return {"type": kind, **row}


class GrpcReceiver(Receiver):
    """Pull one ordered replay. Hold its end until the RPC finishes successfully."""

    type = "grpc"

    def __init__(self, name, endpoint, log, *, stream_id=None):
        super().__init__(name, log)
        validate_endpoint(endpoint)
        self.endpoint = endpoint
        self.sid = stream_id or f"{name}-0"
        self.channel = self.call = self.reader = self.pending = None
        self.end = None
        self.counts["cut_streams"] = 0

    def start(self):
        try:
            import grpc
            from google.protobuf.empty_pb2 import Empty
            from replay_pb2_grpc import ReplayStub
        except ImportError as exc:
            raise ConfigError("grpc receiver requires grpcio and the importable Python bindings from "
                              "sdk/grpc/generate.py") from exc
        self.channel = grpc.insecure_channel("ipv4:" + self.endpoint, options=(
            ("grpc.enable_http_proxy", 0), ("grpc.enable_retries", 0),
        ))
        self.call = ReplayStub(self.channel).Subscribe(Empty())
        self.reader = ThreadPoolExecutor(max_workers=1, thread_name_prefix="collector-grpc")
        self.counts["streams"] += 1

    def poll(self, timeout):
        import grpc

        if self.done:
            return []
        if self.pending is None:
            self.pending = self.reader.submit(next, self.call)
        try:
            event = self.pending.result(timeout=max(0, timeout))
            self.pending = None
            if self.end is not None:
                raise ValueError("event after end")
            row = _event(event)
        except TimeoutError:
            return []
        except StopIteration:
            if self.end is None:
                return self.finish()
            self.done = True
            self.counts["ended_streams"] += 1
            self.counts["items"] += 1
            return [(self.sid, self.end), status(self.sid, "closed")]
        except (grpc.RpcError, ValueError):
            return self.finish()
        if row["type"] == "end":
            self.end = row
            return []
        self.counts["items"] += 1
        return [(self.sid, row)]

    def finish(self):
        if self.done or self.call is None:
            return []
        self.call.cancel()
        self.done = True
        self.counts["cut_streams"] += 1
        return [status(self.sid, "lost", "replay incomplete")]

    def stop(self):
        self.finish()
        if self.channel is not None:
            self.channel.close()
        if self.reader is not None:
            self.reader.shutdown(wait=True)
