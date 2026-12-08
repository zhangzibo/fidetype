"""Default data locations for the MEG decoder commands."""
import os
from pathlib import Path


def data_directory(*parts: str) -> str:
    """Use FIDETYPE_BCI_DATA set before import, or the current user's bci-data."""
    configured = os.environ.get("FIDETYPE_BCI_DATA")
    root = Path(configured).expanduser() if configured else Path.home() / "bci-data"
    return str(root.joinpath(*parts))
