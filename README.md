# Zero Starter

**60-minute challenge: build a persistent agent that does one unique task.**

A small Python agent for your laptop: a model, a bounded loop, tools, approval,
Markdown memory and two wake-up examples. No Docker or server. Start without an
API key, then make it your own. Patterns adapted from the owner's Zero AI PA
project: one model adapter, central tool approval, bounded execution and untrusted
data envelopes. This is a standalone teaching implementation.

## Five-minute quick start

You need Python 3.12+ and [uv](https://docs.astral.sh/uv/getting-started/installation/).
If uv is missing, install it, then reopen your terminal:

Windows PowerShell:

```powershell
winget install --id astral-sh.uv -e
```

Mac Terminal (with Homebrew):

```sh
brew install uv
```

Download this repo using **Code → Download ZIP**, extract it, and open a terminal
in the extracted folder. Or, after this repository is published:

```sh
git clone https://github.com/SukinShetty/zero-starter.git
cd zero-starter
```

Run these same commands on Windows and Mac:

```sh
uv sync --locked
uv run zero-starter --fake-model
```

uv can download Python 3.12 if needed. The first dependency install needs internet;
fake mode itself does not. No virtual environment activation or `.env` is needed.

At `You>`, try these one at a time:

```text
time
read welcome.txt
note Build a reading buddy
remember My task is a reading buddy
memory
/quit
```

For `note` and `remember`, inspect the write request and type **yes** to save.
Any other answer denies it. Restart and enter `memory`: the approved fact remains.
Notes append to `workspace/notes.md`; memory appends to `data/memory.md`.
These local files are gitignored. Ordinary conversation history is not saved.

The fake model is a script recognizing those five commands. Other prompts return
the time. It exercises real tools and approvals but does not reason, summarize or
automatically use a new custom tool. Use a live model or extend `Brain._fake()`
when demonstrating your own tool.

**Paths with spaces:** quote shell paths, e.g. `cd "C:\Users\Your Name\zero-starter"`
or `cd "/Users/Your Name/zero-starter"`. Inside the agent, type
`read my file.txt` without quotes. Tool paths are workspace-relative and use `/`.
Config paths resolve relative to the config file, including when invoked elsewhere:

```sh
uv run zero-starter --config "path with spaces/config.toml" --fake-model --prompt time
```

## Your 60 minutes

| Minutes | Deliverable |
| --- | --- |
| 0–5 | Run the fake demo; approve one write and deny another. |
| 5–10 | Fill in [TASK_CARD.md](TASK_CARD.md): pick one useful, distinctive task. |
| 10–30 | Edit `task` in `config.toml`; add or adapt one tool. |
| 30–40 | Choose a wake-up trigger and one fact worth remembering. |
| 40–50 | Test the task, denial, restart and step limit. |
| 50–60 | Rehearse a two-minute demo and explain the approval moment. |

Ideas: a study-note question maker, a recipe substitution notebook, or a daily
one-sentence language coach. Keep the task narrow enough to show one useful result.

## Switch models in one line

Install the optional live adapter once:

```sh
uv sync --locked --extra live
```

Copy `.env.example` to `.env`: `Copy-Item .env.example .env` in PowerShell, or
`cp .env.example .env` on Mac. Open `.env` in your editor and fill only the key
for your chosen provider. Do not paste secrets into prompts or workspace files.

Change **only the `model = ...` line** in `config.toml`:

| Provider | Example model line | Key in `.env` |
| --- | --- | --- |
| Anthropic | `model = "anthropic/claude-sonnet-5-5"` | `ANTHROPIC_API_KEY` |
| OpenAI | `model = "openai/gpt-4.1-mini"` | `OPENAI_API_KEY` |
| OpenRouter | `model = "openrouter/anthropic/claude-sonnet-5.5"` | `OPENROUTER_API_KEY` |

Use a tool-capable model currently available to your account; replace the example
ID when needed. Keep exactly one active model line. Provider billing is separate
from chat subscriptions. Real calls go through [LiteLLM](https://docs.litellm.ai/docs/completion/function_call).

```sh
uv run --extra live zero-starter
```

Keep `--extra live` on live run commands so uv retains the optional dependencies.
Set `max_steps` in `config.toml` (1–20, default 6). A wake makes at most that many
model calls and tool executions, one tool per turn. A request for multiple tools
stops without executing that turn. There is no automatic provider fallback.

## How it fits together

```text
terminal / Telegram / trigger
             |
             v
  agent.py: load memory -> brain -> tool request -> repeat (bounded)
                                    |
                                    v
                       tools.py: validate arguments
                          read -> run
                          write -> owner says yes -> run
                                    |
                                    v
                         untrusted result -> brain
```

`brain.py` is the only live model adapter. `tools.py` contains the registry and
four examples: `current_time`, `read_file`, `save_note`, `save_memory`.
`triggers.py` contains the wake-up examples; `channels.py` handles input/output.
Change the owner-written task in `config.toml` to specialize your agent.

## Add your tool

Find **ADD YOUR TOOL HERE** in `src/zero_starter/tools.py`. Uncomment the working
`word_count` example, or copy this pattern inside `build_registry()` before its return:

```python
tools.append(Tool(
    "word_count", "Count words in a workspace file.", "read",
    schema(path="Relative file path"),
    lambda path: len(read_file(path).split()),
))
```

The name identifies the tool; the description tells the model when to use it.
The schema requires a string `path`; the handler does the work. Use `"write"`
for anything that changes a file or an external service. The registry asks the
owner before calling a write handler; **do not call handlers directly from the
agent or a trigger**. Read handlers must not hide writes. Never add a generic
shell execution tool for this challenge.

After adding the example, try a live prompt: `Count the words in welcome.txt`.
For an offline check, add a fake command or a test calling
`registry.execute("word_count", {"path": "welcome.txt"})`.

## Add your trigger

A schedule fires once after the requested delay and then exits:

```sh
uv run zero-starter --fake-model --wake-after 5 --trigger-prompt "note Scheduled check-in"
```

It wakes after five seconds, proposes the note, and waits for your terminal approval.
Watch the workspace in another run:

```sh
uv run zero-starter --fake-model --watch
```

After `Triggers ready`, create **a new** `workspace/idea.txt` in your editor and
save a sentence in it. The agent wakes and reads it. The watcher waits for one
stable poll (about 1–2 seconds). Existing files, edits, subfolders, hidden files,
links and non-text files do not trigger it. A filename wakes at most once per
process. A file still being written can require another attempt after it settles.
Use `--watch --wake-after 5` to enable both examples together. In live mode,
the default trigger prompt asks for a useful note; in fake mode, the file trigger
only reads the new file unless you provide a `note ...` trigger prompt.

Find **ADD YOUR TRIGGER HERE** in `src/zero_starter/triggers.py` for a commented,
working one-time reminder. Implement `poll()` returning `Event(prompt, data)`
objects; register your source in the `sources` list in `__main__.py`'s event branch
and start with `--watch`. Keep `prompt` owner-written and place external details
in `data`, which the loop tags as untrusted.

Keep the terminal open; Ctrl+C stops. Schedules and watcher state are in memory,
so there is no catch-up while the program is closed or after restart. Only the
approved Markdown memory persists. Triggers run sequentially, and a pending
approval pauses polling. Choose terminal chat, triggers, or Telegram per process;
run one process against a given workspace/data pair at a time.

## Optional Telegram channel

1. In Telegram, use the official **@BotFather** to create a bot with `/newbot`.
2. Put its token in `TELEGRAM_BOT_TOKEN` in your local `.env`.
3. Get your numeric user ID from Telegram's **@userinfobot** (send `/start`);
   set `TELEGRAM_OWNER_ID` to that number. It is not your `@username`.
4. Open a private chat with your new bot and send `/start`.
5. Start `uv run zero-starter --fake-model --channel telegram`, or
   `uv run --extra live zero-starter --channel telegram` with a provider key.
6. Message `time`, then `note My Telegram idea`. Approve the latter **in the
   laptop terminal**, then see the result in Telegram. Typing yes in Telegram
   does not approve a pending action.

Only private text messages whose sender and chat ID both match the configured
owner are accepted. Groups and other senders are ignored. The adapter uses
[Telegram long polling](https://core.telegram.org/bots/api#getupdates); it needs
internet, even with the fake model. Use a fresh bot without a webhook or another
poller. Pending Telegram messages may arrive on startup; there is no durable
message deduplication. Keep the terminal attended for approvals.

## Two-minute demo

1. **0:00–0:25:** Start fake mode; type `read welcome.txt` to show a free read.
2. **0:25–0:50:** Type `note Build a reading buddy`; answer `no`. Repeat and
   answer `yes`. Show `workspace/notes.md` and the exact approval request.
3. **0:50–1:15:** Type `remember My agent is a reading buddy`; approve, `/quit`,
   restart, then type `memory` to prove persistence.
4. **1:15–1:45:** Exit chat. Run the five-second schedule above and approve its note.
5. **1:45–2:00:** Read your task card's demo line and point to your added tool
   or trigger. For a folder-watcher demo, substitute it for the schedule step.

## Offline tests

```sh
uv sync --locked
uv run --offline pytest -q
```

Tests block network connections and use temporary folders and synthetic keys.
They cover approval, model routing with stubs, step limits, untrusted results,
memory after restart, file access, triggers, Telegram filtering and paths with
spaces. The symlink test skips on Windows if creating symlinks is unavailable.
The workflow installs dependencies first, then tests on Windows, macOS and Linux
with `contents: read` permissions. Live provider calls are not part of the tests.

## Boundaries

This is teaching code for a trusted local owner. Tool results, memory and event
payloads carry an untrusted tag; tags guide the model, while the registry enforces
write approval independently. Files are limited to small UTF-8 `.txt`, `.md`,
`.csv` and `.json` files inside the workspace, with traversal and links rejected.
The starter is not hardened against another process racing filesystem changes.
Use workshop data; live models receive prompts, loaded memory and tool results.
Keep secrets in the ignored `.env`, and review added tools before using them.

## Next steps

- Sandbox: isolate arbitrary code execution before adding a code-running tool.
- Voice: add transcription and speech output with explicit approval controls.
- WhatsApp: add an authenticated messaging adapter.
- Deploy: add supervised operation and restart handling on an always-on host.
- Advanced layers: add durable schedules, sessions, compaction, budgets and richer memory only when needed.
