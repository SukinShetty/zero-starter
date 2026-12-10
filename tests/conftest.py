import socket

import pytest

from zero_starter.safety import KEYS


@pytest.fixture(autouse=True)
def offline(monkeypatch):
    """No test can connect to a provider or inherit real provider credentials."""
    for name in (*KEYS, "TELEGRAM_OWNER_ID"):
        monkeypatch.delenv(name, raising=False)

    def blocked(*args, **kwargs):
        raise AssertionError("Tests must not access the network")

    monkeypatch.setattr(socket.socket, "connect", blocked)
    monkeypatch.setattr(socket, "create_connection", blocked)


@pytest.fixture
def folders(tmp_path):
    workspace, data = tmp_path / "Owner With Spaces" / "workspace", tmp_path / "private data"
    workspace.mkdir(parents=True)
    data.mkdir()
    return workspace, data
