import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))


@pytest.fixture(autouse=True)
def isolated(tmp_path, monkeypatch):
    monkeypatch.setenv("CLIPSCRIPT_DATA_DIR", str(tmp_path / "data"))
    monkeypatch.setenv("CLIPSCRIPT_OUT_DIR", str(tmp_path / "out"))
    monkeypatch.setenv("CLIPSCRIPT_ALLOW_HTTP", "1")
    monkeypatch.delenv("CLIPSCRIPT_DEV", raising=False)
    yield
