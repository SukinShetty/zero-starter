"""Every model-triggered write passes through Registry.execute, even memory."""

from copy import deepcopy
from dataclasses import dataclass
from datetime import datetime
import json
from pathlib import Path
from typing import Callable

from jsonschema import Draft202012Validator, ValidationError

from zero_starter.safety import LIMIT, read_text, redact, safe_path, untrusted


def schema(**fields):
    return {"type": "object", "properties": {
        name: {"type": "string", "minLength": 1, "maxLength": LIMIT, "description": description}
        for name, description in fields.items()
    }, "required": list(fields), "additionalProperties": False}


@dataclass(frozen=True)
class Tool:
    name: str
    description: str
    risk: str
    parameters: dict
    handler: Callable


def terminal_approval(name, arguments) -> bool:
    # JSON escaping makes terminal control sequences in proposed text inert.
    print("\nWRITE REQUEST " + name)
    print(redact(json.dumps(arguments, ensure_ascii=True, indent=2)))
    try:
        return input("Approve this exact action? Type yes (anything else denies): ").strip().lower() == "yes"
    except (EOFError, KeyboardInterrupt):
        return False


class Registry:
    def __init__(self, tools, approve=terminal_approval):
        self._tools = {}
        self.approve = approve
        for tool in tools:
            if tool.risk not in {"read", "write"} or tool.name in self._tools or not callable(tool.handler):
                raise ValueError("Each tool needs a unique name, handler, and read/write risk.")
            Draft202012Validator.check_schema(tool.parameters)
            self._tools[tool.name] = deepcopy(tool)

    def definitions(self):
        return [{"type": "function", "function": {
            "name": t.name, "description": t.description, "parameters": deepcopy(t.parameters),
        }} for t in self._tools.values()]

    def execute(self, name, arguments):
        tool = self._tools.get(name)
        if tool is None:
            return untrusted({"status": "error", "message": "Unknown tool."})
        args = deepcopy(arguments)
        try:
            Draft202012Validator(tool.parameters).validate(args)
        except ValidationError:
            return untrusted({"status": "error", "message": "Invalid tool arguments."})
        # The approval callback gets a COPY: it cannot change the approved action.
        if tool.risk == "write" and self.approve(name, deepcopy(args)) is not True:
            return untrusted({"status": "denied", "message": "Owner did not approve; nothing changed."})
        try:
            return untrusted({"status": "ok", "result": tool.handler(**args)})
        except (OSError, ValueError, UnicodeError):
            return untrusted({"status": "error", "message": "Tool failed. Check the path, file type and size."})


def memory_snapshot(data_dir: Path) -> str:
    path = safe_path(data_dir, "memory.md")
    return read_text(path) if path.exists() else "(No saved memory yet.)"


def build_registry(workspace: Path, data_dir: Path, approve=terminal_approval):
    def read_file(path):
        return read_text(safe_path(workspace, path))

    def append_text(root, name, text):
        path = safe_path(root, name)
        previous = read_text(path) if path.exists() else ""
        updated = previous + text + "\n"
        if len(updated) > LIMIT:
            raise ValueError("File is full; trim it manually before adding more.")
        path.parent.mkdir(parents=True, exist_ok=True)
        # Append only: a note cannot silently replace an existing document.
        with path.open("a", encoding="utf-8", newline="\n") as stream:
            stream.write(text + "\n")
        return f"Saved to {name}."

    tools = [
        Tool("current_time", "Get the current local time with UTC offset.", "read", schema(),
             lambda: datetime.now().astimezone().isoformat(timespec="seconds")),
        Tool("read_file", "Read a small UTF-8 text file in the workspace.", "read", schema(path="Relative file path"), read_file),
        Tool("save_note", "Append text to notes.md in the workspace; requires owner approval.", "write", schema(text="Exact note to append"),
             lambda text: append_text(workspace, "notes.md", text)),
        Tool("save_memory", "Append a durable fact to memory.md; requires owner approval.", "write", schema(text="Exact fact to remember"),
             lambda text: append_text(data_dir, "memory.md", text)),
    ]

    # ADD YOUR TOOL HERE: copy this entry, then change its name and function.
    # A read tool must have NO write side effects. Use "write" for any change.
    # schema() describes the arguments the model may supply; no shell commands.
    # tools.append(Tool("word_count", "Count words in a workspace file.", "read",
    #                   schema(path="Relative file path"),
    #                   lambda path: len(read_file(path).split())))
    return Registry(tools, approve)
