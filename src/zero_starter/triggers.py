"""Polling examples: no server, background thread, or extra dependencies."""

from dataclasses import dataclass
from pathlib import Path
import time

from zero_starter.safety import safe_path


@dataclass(frozen=True)
class Event:
    prompt: str                # Owner-written instruction, never file content.
    data: dict                # External details will be tagged as untrusted.


class ScheduledWake:
    """Fire once N seconds after startup (not a durable calendar schedule)."""
    def __init__(self, seconds, prompt, clock=time.monotonic):
        self.clock, self.due, self.prompt = clock, clock() + seconds, prompt

    def poll(self):
        if self.due is not None and self.clock() >= self.due:
            self.due = None
            return [Event(self.prompt, {"source": "scheduled_wake"})]
        return []


class WatchedFolder:
    """New direct child files only; wait for the size/mtime to settle one poll."""
    def __init__(self, root: Path, prompt):
        self.root, self.prompt = root, prompt
        self.seen = set(self._snapshot())  # Existing files do not wake the agent.
        self.pending = {}

    def _snapshot(self):
        found = {}
        for child in self.root.iterdir():
            try:
                path = safe_path(self.root, child.name)
                info = path.stat()
                found[child.name] = (info.st_size, info.st_mtime_ns)
            except (OSError, ValueError):
                continue
        return found

    def poll(self):
        current = self._snapshot()
        events = []
        for name, signature in current.items():
            if name not in self.seen and self.pending.get(name) == signature:
                events.append(Event(self.prompt, {"source": "new_file", "path": name}))
                self.seen.add(name)
        self.pending = {name: sig for name, sig in current.items() if name not in self.seen}
        return events


# ADD YOUR TRIGGER HERE: implement poll() returning a list of Event objects.
# Keep the instruction owner-written; put outside content in Event.data.
# Never call a tool handler here. Every event must go through agent.run().
# Example: a once-per-process reminder. To enable it, append MyTrigger() to
# the `sources` list in __main__.py (inside the event-mode branch).
# class MyTrigger:
#     def __init__(self):
#         self.sent = False
#     def poll(self):
#         if self.sent:
#             return []
#         self.sent = True
#         return [Event("Suggest one useful next step.", {"source": "my_trigger"})]
