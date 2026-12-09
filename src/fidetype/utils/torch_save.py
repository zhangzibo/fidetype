"""Checkpoint publication for historical trainers using a sibling .tmp file."""

from pathlib import Path

from fidetype.utils.atomic import replace_retry


def save_checkpoint(payload, target: Path) -> None:
    import torch

    pending = target.with_suffix(".tmp")
    torch.save(payload, pending)
    replace_retry(pending, target)
