"""Run with `uv run zero-starter --fake-model`. Ctrl+C always exits."""

import argparse
import math
from pathlib import Path
import time
import tomllib

from dotenv import load_dotenv

from zero_starter.agent import Agent
from zero_starter.brain import Brain
from zero_starter.channels import Telegram, terminal_send
from zero_starter.tools import build_registry
from zero_starter.triggers import ScheduledWake, WatchedFolder


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--fake-model", action="store_true", help="Offline scripted model; no key needed")
    parser.add_argument("--config", type=Path, default=Path("config.toml"))
    parser.add_argument("--prompt", help="Run one prompt and exit")
    parser.add_argument("--channel", choices=["terminal", "telegram"], default="terminal")
    parser.add_argument("--watch", action="store_true", help="Wake on new files in the workspace")
    parser.add_argument("--wake-after", type=float, metavar="SECONDS", help="One scheduled wake after N seconds")
    parser.add_argument("--trigger-prompt", default="Read the new file if provided, then propose one useful note.")
    args = parser.parse_args()
    event_mode = args.watch or args.wake_after is not None
    if args.wake_after is not None and (not math.isfinite(args.wake_after) or args.wake_after <= 0):
        parser.error("--wake-after must be a finite positive number")
    if (event_mode and (args.prompt is not None or args.channel == "telegram")) or (args.prompt is not None and args.channel == "telegram"):
        parser.error("Choose one mode: terminal chat, --prompt, triggers, or Telegram")
    try:
        config_path = args.config.resolve()
        config = tomllib.loads(config_path.read_text(encoding="utf-8"))
        base = config_path.parent
        # Offline terminal runs never open a credential file.
        if not args.fake_model or args.channel == "telegram":
            load_dotenv(base / ".env", override=False)
        workspace = (base / config["workspace"]).resolve()
        data_dir = (base / config["data_dir"]).resolve()
        workspace.mkdir(parents=True, exist_ok=True)
        data_dir.mkdir(parents=True, exist_ok=True)
        agent = Agent(Brain(config["model"], args.fake_model), build_registry(workspace, data_dir),
                      data_dir, config["task"], config["max_steps"])
        if args.prompt is not None:
            terminal_send(agent.run(args.prompt))
        elif event_mode:
            sources = []
            if args.watch:
                sources.append(WatchedFolder(workspace, args.trigger_prompt))
            if args.wake_after is not None:
                sources.append(ScheduledWake(args.wake_after, args.trigger_prompt))
            terminal_send("Triggers ready. Keep this terminal open; Ctrl+C stops. Writes ask here.")
            while True:
                for source in sources:
                    for event in source.poll():
                        terminal_send("Wake: " + str(event.data))
                        terminal_send(agent.run(event.prompt, event=event.data))
                if not args.watch and all(s.due is None for s in sources if isinstance(s, ScheduledWake)):
                    break
                time.sleep(1)
        elif args.channel == "telegram":
            channel = Telegram()
            terminal_send("Telegram ready. Write approvals appear in THIS terminal; keep it open.")
            channel.send("Workshop agent online. Writes need approval in the laptop terminal.")
            while True:
                for prompt in channel.poll():
                    channel.send(agent.run(prompt))
        else:
            terminal_send("Workshop agent ready. Fake commands: time | read welcome.txt | note TEXT | remember TEXT | memory. /quit exits.")
            while True:
                prompt = input("You> ").strip()
                if prompt == "/quit":
                    break
                if prompt:
                    terminal_send(agent.run(prompt))
    except (KeyboardInterrupt, EOFError):
        terminal_send("\nStopped.")
    except (OSError, ValueError, KeyError, TypeError) as error:
        # File/system errors may expose private paths. ValueErrors are our safe messages.
        message = str(error) if type(error) is ValueError else "Check config.toml and access to the configured folders."
        terminal_send("Error: " + message)
        raise SystemExit(1) from None


if __name__ == "__main__":
    main()
