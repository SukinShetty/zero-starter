import sys

import pytest

from zero_starter.__main__ import main
from zero_starter.channels import Telegram, terminal_send
from zero_starter.triggers import ScheduledWake, WatchedFolder


def test_schedule_fires_once():
    now = [100]
    source = ScheduledWake(10, "time", clock=lambda: now[0])
    assert source.poll() == []
    now[0] = 110
    assert source.poll()[0].data == {"source": "scheduled_wake"}
    assert source.poll() == []


def test_watch_ignores_existing_and_waits_until_stable(folders):
    workspace = folders[0]
    (workspace / "old.txt").write_text("old")
    watch = WatchedFolder(workspace, "Review the file")
    assert watch.poll() == []
    new = workspace / "new idea.txt"
    new.write_text("part")
    assert watch.poll() == []
    new.write_text("completed idea")
    assert watch.poll() == []
    assert watch.poll()[0].data["path"] == "new idea.txt"
    assert watch.poll() == []
    new.write_text("an edit is not a new file")
    assert watch.poll() == []


def test_watch_ignores_secrets_directories_and_disappearing_files(folders):
    workspace = folders[0]
    watch = WatchedFolder(workspace, "Review")
    (workspace / ".env").write_text("synthetic")
    (workspace / "folder.txt").mkdir()
    temporary = workspace / "temporary.txt"
    temporary.write_text("gone soon")
    assert watch.poll() == []
    temporary.unlink()
    assert watch.poll() == []


def test_telegram_accepts_only_owner_private_text(monkeypatch):
    def update(number, chat=123, sender=123, kind="private", text="time"):
        return {"update_id": number, "message": {"chat": {"id": chat, "type": kind}, "from": {"id": sender}, "text": text}}
    channel = Telegram("synthetic-token", "123")
    monkeypatch.setattr(channel, "_api", lambda *args, **kwargs: [update(1), update(2, sender=456), update(3, kind="group"), update(4, chat=456), update(5, text=None)])
    assert channel.poll() == ["time"]
    assert channel.offset == 6


def test_telegram_sends_only_to_owner(monkeypatch):
    channel, sent = Telegram("synthetic-token", "123"), []
    monkeypatch.setattr(channel, "_api", lambda method, **kwargs: sent.append((method, kwargs)))
    channel.send("x" * 4500)
    assert len(sent) == 3
    assert all(payload["chat_id"] == "123" and "parse_mode" not in payload for _, payload in sent)


def test_telegram_error_hides_token(monkeypatch):
    def fail(*args, **kwargs):
        raise OSError("synthetic-token")
    monkeypatch.setattr("zero_starter.channels.urlopen", fail)
    with pytest.raises(ValueError) as caught:
        Telegram("synthetic-token", "123").poll()
    assert "synthetic-token" not in str(caught.value)


def test_terminal_escapes_control_characters(capsys):
    terminal_send("hello\x1b[2J\nworld")
    output = capsys.readouterr().out
    assert "\x1b" not in output and "world" in output


def config_file(tmp_path):
    root = tmp_path / "Folder With Spaces"
    root.mkdir()
    config = root / "my config.toml"
    config.write_text('model="unused"\nmax_steps=6\nworkspace="my workspace"\ndata_dir="my data"\ntask="Helper"\n', encoding="utf-8")
    return config


def test_cli_paths_spaces_and_restart(tmp_path, monkeypatch, capsys):
    config = config_file(tmp_path)
    monkeypatch.setattr("zero_starter.__main__.load_dotenv", lambda *a, **k: pytest.fail("fake mode opened .env"))
    monkeypatch.setattr("builtins.input", lambda _: "yes")
    monkeypatch.setattr(sys, "argv", ["zero-starter", "--config", str(config), "--fake-model", "--prompt", "remember a useful fact"])
    main()
    monkeypatch.setattr(sys, "argv", ["zero-starter", "--config", str(config), "--fake-model", "--prompt", "memory"])
    main()
    assert "a useful fact" in capsys.readouterr().out
    assert (config.parent / "my data" / "memory.md").read_text() == "a useful fact\n"


@pytest.mark.parametrize("args", [["--wake-after", "0"], ["--wake-after", "nan"], ["--watch", "--prompt", "hi"], ["--watch", "--channel", "telegram"]])
def test_invalid_cli_options(monkeypatch, args):
    monkeypatch.setattr(sys, "argv", ["zero-starter", *args])
    with pytest.raises(SystemExit) as caught:
        main()
    assert caught.value.code == 2
