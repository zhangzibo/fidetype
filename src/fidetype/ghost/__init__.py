"""Ghost layer: body-sensor state signals with calibrated confidence (roadmap P21).

Owned by the orchestrator. Sub-packages:

- ``fidetype.ghost.contract``: the frozen interface between detectors and the pipeline.
- ``fidetype.ghost.detectors``: state detectors (Claude lane, science).
- ``fidetype.ghost.io``: sensor bridges, pipeline, storage (Codex lane, engineering).

See ``wiki/questions/ghost-layer-work-split.md``.
"""
