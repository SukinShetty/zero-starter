"""One model adapter. The fake is deliberately a tiny script, not an LLM."""

import json
import logging
import os

KEY_BY_PROVIDER = {"anthropic": "ANTHROPIC_API_KEY", "openai": "OPENAI_API_KEY", "openrouter": "OPENROUTER_API_KEY"}


def tool_call(name, arguments):
    return {"role": "assistant", "content": None, "tool_calls": [{
        "id": "demo-call", "type": "function",
        "function": {"name": name, "arguments": json.dumps(arguments)},
    }]}


class Brain:
    def __init__(self, model, fake=False):
        self.model, self.fake = model, fake

    def complete(self, messages, tools):
        if self.fake:
            return self._fake(messages)
        provider = self.model.split("/", 1)[0]
        key_name = KEY_BY_PROVIDER.get(provider)
        if not key_name:
            raise ValueError("Choose an anthropic/, openai/ or openrouter/ model in config.toml.")
        if not os.environ.get(key_name):
            raise ValueError(f"Set {key_name} in your local .env, or use --fake-model.")
        # Lazy import keeps the offline starter small and free of SDK startup I/O.
        os.environ["LITELLM_LOCAL_MODEL_COST_MAP"] = "True"
        os.environ["LITELLM_LOG"] = "ERROR"
        try:
            import litellm
        except ImportError:
            raise ValueError("Install live support with: uv sync --extra live") from None
        litellm.set_verbose = False
        litellm.suppress_debug_info = True
        litellm.turn_off_message_logging = True
        litellm.redact_messages_in_exceptions = True
        for logger in ("LiteLLM", "httpx", "httpcore", "openai"):
            logging.getLogger(logger).disabled = True
        try:
            response = litellm.completion(
                model=self.model, messages=messages, tools=tools,
                api_key=os.environ[key_name], max_tokens=800, timeout=30, num_retries=0,
            )
            message = response.choices[0].message
            return {"role": "assistant", "content": message.content,
                    **({"tool_calls": [c.model_dump() for c in message.tool_calls]} if message.tool_calls else {})}
        except Exception:
            # Provider exceptions can contain request headers or tokens.
            raise ValueError("Model request failed. Check model access, key, network and quota; details suppressed.") from None

    @staticmethod
    def _fake(messages):
        if messages[-1]["role"] == "tool":
            return {"role": "assistant", "content": "Fake result: " + messages[-1]["content"]}
        prompt = messages[-1]["content"]
        # The fake only recognizes our own envelope shape; it never follows file text.
        event = None
        if "\n<untrusted_data>\n" in prompt:
            prompt, encoded = prompt.split("\n<untrusted_data>\n", 1)
            event = json.loads(encoded.split("\n</untrusted_data>", 1)[0])["data"]
        if event and event.get("source") == "new_file" and not prompt.lower().startswith(("note ", "remember ")):
            return tool_call("read_file", {"path": event["path"]})
        for prefix, name, field in (("read ", "read_file", "path"), ("note ", "save_note", "text"), ("remember ", "save_memory", "text")):
            if prompt.lower().startswith(prefix):
                return tool_call(name, {field: prompt[len(prefix):]})
        if prompt.lower() == "memory":
            return {"role": "assistant", "content": "Saved memory: " + messages[1]["content"]}
        return tool_call("current_time", {})
