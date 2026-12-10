"""Small data boundaries, not an operating-system sandbox."""

import json
import os
from pathlib import Path, PurePosixPath
import stat

KEYS = ("ANTHROPIC_API_KEY", "OPENAI_API_KEY", "OPENROUTER_API_KEY", "TELEGRAM_BOT_TOKEN")
LIMIT = 12_000


def redact(text: str) -> str:
    for name in KEYS:
        value = os.environ.get(name, "")
        if value:
            text = text.replace(value, "[REDACTED]")
    return text


def untrusted(data, source="tool_result") -> str:
    # Escape angle brackets so a file cannot close its own delimiters.
    payload = json.dumps({"trust": "untrusted", "source": source, "data": data}, ensure_ascii=True)
    payload = redact(payload).replace("<", "\\u003c").replace(">", "\\u003e")
    return f"<untrusted_data>\n{payload}\n</untrusted_data>"


def safe_path(root: Path, relative: str) -> Path:
    """Allow portable relative names only; reject traversal, secrets and links."""
    parts = PurePosixPath(relative).parts
    devices = {"CON", "PRN", "AUX", "NUL", *(f"{p}{n}" for p in ("COM", "LPT") for n in range(10))}
    if not parts or relative.startswith("/") or any(
        p.startswith(".") or p.endswith((" ", "."))
        or any(c in p for c in ':\\<>"|?*') or any(ord(c) < 32 for c in p)
        or p.split(".")[0].upper() in devices for p in parts
    ):
        raise ValueError("Use a relative text-file path inside the workspace (forward slashes).")
    root = root.resolve()
    path = root.joinpath(*parts)
    for candidate in (path, *path.parents):
        if candidate == root:
            break
        if candidate.is_symlink() or candidate.is_junction():
            raise ValueError("Links are not allowed.")
    if not path.resolve().is_relative_to(root):
        raise ValueError("Path leaves the workspace.")
    if path.suffix.lower() not in {".txt", ".md", ".csv", ".json"}:
        raise ValueError("Use .txt, .md, .csv or .json files only.")
    if path.exists():
        info = path.stat()
        if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1:
            raise ValueError("Use a regular file without hard links.")
    return path


def read_text(path: Path) -> str:
    with path.open("r", encoding="utf-8") as stream:
        text = stream.read(LIMIT + 1)
    if len(text) > LIMIT:
        raise ValueError("File is too large for this starter (12,000 characters).")
    return text
