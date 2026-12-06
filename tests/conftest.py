import os
from pathlib import Path

import pytest

# Keep matplotlib's imported-by-MediaPipe cache in the writable test workspace.
cache = Path(__file__).resolve().parents[1] / "artifacts" / "matplotlib"
cache.mkdir(parents=True, exist_ok=True)
os.environ.setdefault("MPLCONFIGDIR", str(cache))


@pytest.fixture(scope="session", autouse=True)
def desktop_application():
    # The native Qt platform must outlive all widgets and deferred deletions.
    from PySide6.QtWidgets import QApplication

    return QApplication.instance() or QApplication([])
