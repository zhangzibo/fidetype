"""Optional local Arrow IPC and Parquet files containing text-free decision rows."""

import os
import tempfile
from contextlib import ExitStack
from pathlib import Path

from fidetype.collector.config import ConfigError
from fidetype.collector.exporters import Exporter
from fidetype.trust.policy import Action


_ACTIONS = frozenset(action.value for action in Action)


class DecisionFileExporter(Exporter):
    def __init__(self, name, log, path, encoding, batch_rows):
        super().__init__(name, log)
        try:
            import pyarrow as pa
            if encoding == "parquet":
                from pyarrow.parquet import ParquetWriter as new_writer
            else:
                from pyarrow.ipc import new_file as new_writer
        except ImportError as exc:
            raise ConfigError(f"exporters.{name}: install pyarrow to write {encoding} files") from exc
        self.type = encoding
        self.path = Path(path)
        self.batch_rows = batch_rows
        self.pa = pa
        self.new_writer = new_writer
        self.schema = pa.schema([("action", pa.string()), ("is_final", pa.bool_()), ("p_top1", pa.float64())])
        self.rows = []
        self.writer = None
        self.staged_path = None
        self.resources = ExitStack()
        self.failed = False

    def start(self):
        if self.path.exists():
            raise FileExistsError(f"exporters.{self.name}: output already exists")

    def _flush(self):
        if not self.rows:
            return
        if self.writer is None:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            file = self.resources.enter_context(tempfile.NamedTemporaryFile(dir=self.path.parent, delete=False))
            self.staged_path = Path(file.name)
            self.writer = self.resources.enter_context(self.new_writer(file, self.schema))
        self.writer.write_table(self.pa.Table.from_pylist(self.rows, schema=self.schema))
        self.rows.clear()

    def discard(self):
        self.rows.clear()
        try:
            self.resources.close()
        finally:
            self.writer = None
            if self.staged_path is not None:
                self.staged_path.unlink(missing_ok=True)
                self.staged_path = None

    def export(self, items):
        if self.failed:
            raise OSError(f"exporters.{self.name}: previous write failed")
        try:
            for _, event in items:
                if event.get("type") != "trust_decision":
                    continue
                action = event.get("action")
                final = event.get("is_final")
                prob = event.get("p_top1")
                self.rows.append({
                    "action": action if isinstance(action, str) and action in _ACTIONS else None,
                    "is_final": final if type(final) is bool else None,
                    "p_top1": prob if type(prob) in (int, float) and 0 <= prob <= 1 else None,
                })
                self.counts["exported"] += 1
                if len(self.rows) == self.batch_rows:
                    self._flush()
        except Exception:
            self.failed = True
            self.discard()
            raise

    def stop(self):
        try:
            self._flush()
            if self.staged_path is not None:
                self.resources.close()
                # Publish the complete footer and all batches without replacing a competing writer.
                os.link(self.staged_path, self.path)
        finally:
            self.discard()
