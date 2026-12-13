"""Local display ordering for an explicitly granted, check-free live session."""

import hashlib
import json
import zlib
from pathlib import Path
from zipfile import BadZipFile

from fidetype.collector.processors import Processor
from fidetype.collector.receivers import STATUS
from fidetype.trust.offer_provider import LocalRanker, OfferRanking, offer_choices


class LocalOfferProcessor(Processor):
    type = "lm_rescore"

    def __init__(self, name, log, guard, model: Path, controls: Path, controls_sha256: str, *, granted: bool):
        super().__init__(name, log)
        self.guard_step = guard
        self.ranking = None
        self.request = None
        self.session = None
        self.seen_header = False
        self.counts["ranked"] = 0
        if granted:
            try:
                if any(path.resolve().as_posix().startswith("//") for path in (model, controls)):
                    raise ValueError("local files required")
                data = controls.read_bytes()
                if hashlib.sha256(data).hexdigest() != controls_sha256:
                    raise ValueError("offer controls changed")
                evidence = json.loads(data)
                provider = LocalRanker(model)
                ranking = OfferRanking(provider, evidence)
                ranking.bind(guard.guard)
                ranking.grant(provider_identity=provider.identity, check_free=True)
                if ranking.active:
                    self.ranking = ranking
            except (OSError, ValueError, KeyError, TypeError, AttributeError, IndexError, BadZipFile, EOFError,
                    zlib.error):
                pass
            if self.ranking is None:
                log("Local offer ranking unavailable. Using guard order.")

    def observe_batch(self, items):
        """Inlet loss or replacement anywhere in this poll closes the grant before dispatch."""
        if self.ranking is None:
            return
        for sid, event in items:
            typ = event.get("type")
            if typ == "header" and not self.seen_header:
                self.seen_header = True
                self.session = sid
            elif (typ in ("header", "end") or
                  (typ == STATUS and event.get("status") in ("lost", "closed", "replaced"))):
                self.revoke()
                return

    def revoke(self):
        if self.ranking is not None:
            self.ranking.revoke()

    def release(self, force):
        if self.request is None:
            return []
        request = self.request
        event = self.ranking.finish(request, request.event, force=force)
        if event is None:
            return []
        self.request = None
        self.counts["ranked"] += int(event is not request.event)
        return [(self.session, event)]

    def _process(self, items):
        out = []
        for sid, event in items:
            out.extend(self.release(force=True))
            if self.ranking is not None and self.session == sid and event.get("type") == "trust_decision":
                result = self.guard_step.results.get((sid, event.get("utterance")))
                if result is not None and offer_choices(result.event) == offer_choices(event):
                    self.request = self.ranking.begin(event, self.guard_step.guard, seq=event.get("seq"))
            if self.request is None:
                out.append((sid, event))
        return out

    def finish(self):
        self.revoke()
        return self.release(force=True)
