"""Terminal by default; optional Telegram long polling, with no listening port."""

import json
import os
from urllib.request import Request, urlopen

from zero_starter.safety import redact


def terminal_send(text):
    # Escape terminal control codes from files/models; keep ordinary newlines.
    safe = "".join(c if c in "\n\t" or (ord(c) >= 32 and not 127 <= ord(c) <= 159)
                   else f"\\u{ord(c):04x}" for c in redact(text))
    print(safe)


class Telegram:
    def __init__(self, token=None, owner_id=None):
        self.token = token or os.environ.get("TELEGRAM_BOT_TOKEN", "")
        self.owner = str(owner_id or os.environ.get("TELEGRAM_OWNER_ID", ""))
        if not self.token or not self.owner.isdigit() or int(self.owner) <= 0:
            raise ValueError("Set TELEGRAM_BOT_TOKEN and numeric TELEGRAM_OWNER_ID in .env.")
        self.offset = 0

    def _api(self, method, **payload):
        request = Request(f"https://api.telegram.org/bot{self.token}/{method}",
                          data=json.dumps(payload).encode(), headers={"Content-Type": "application/json"})
        try:
            with urlopen(request, timeout=35) as response:
                result = json.load(response)
            if not result.get("ok"):
                raise ValueError
            return result["result"]
        except Exception:
            raise ValueError("Telegram request failed. Check token, connection and that only one poller is running.") from None

    def poll(self):
        prompts = []
        for update in self._api("getUpdates", offset=self.offset, timeout=20, allowed_updates=["message"]):
            self.offset = max(self.offset, update["update_id"] + 1)
            message = update.get("message", {})
            chat, sender = message.get("chat", {}), message.get("from", {})
            if (chat.get("type") == "private" and str(chat.get("id")) == self.owner
                    and str(sender.get("id")) == self.owner and not sender.get("is_bot")
                    and isinstance(message.get("text"), str)):
                prompts.append(message["text"])
        return prompts

    def send(self, text):
        # Plain text; no Markdown/HTML interpretation, only the configured owner.
        text = redact(text)
        for start in range(0, len(text), 2000):
            self._api("sendMessage", chat_id=self.owner, text=text[start:start + 2000])
