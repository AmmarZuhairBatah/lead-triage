"""A stand-in for the Groq client so tests never call the API."""
import json
from types import SimpleNamespace


class FakeClient:
    def __init__(self, reply):
        self.reply = reply if isinstance(reply, str) else json.dumps(reply, ensure_ascii=False)
        self.calls = 0
        self.chat = SimpleNamespace(completions=SimpleNamespace(create=self._create))

    def _create(self, **kwargs):
        self.calls += 1
        if isinstance(self.reply, Exception):
            raise self.reply
        msg = SimpleNamespace(content=self.reply)
        usage = SimpleNamespace(prompt_tokens=100, completion_tokens=50)
        return SimpleNamespace(choices=[SimpleNamespace(message=msg)], usage=usage)


class BrokenClient(FakeClient):
    def __init__(self):
        super().__init__("{}")

    def _create(self, **kwargs):
        raise RuntimeError("boom")
