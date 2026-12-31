"""Talks to a local Ollama server. Standard library only."""
import json
import time
import urllib.request

URL = "http://127.0.0.1:11434"


class Model:
    def __init__(self, name="qwen3.5:4b", ctx=8192, temperature=0.3, seed=0, think=False, max_tokens=1500):
        self.name, self.ctx, self.temperature, self.seed = name, ctx, temperature, seed
        self.think, self.max_tokens = think, max_tokens
        self.calls = self.tokens_in = self.tokens_out = 0
        self.seconds = 0.0

    def chat(self, messages, tools=None, schema=None, think=None):
        body = {
            "model": self.name, "messages": messages, "stream": False,
            "think": self.think if think is None else think, "keep_alive": "10m",
            "options": {"num_ctx": self.ctx, "temperature": self.temperature, "seed": self.seed,
                        "num_predict": self.max_tokens, "presence_penalty": 0},
        }
        if tools:
            body["tools"] = tools
        if schema:
            body["format"] = schema
        start = time.time()
        request = urllib.request.Request(URL + "/api/chat", json.dumps(body).encode(), {"Content-Type": "application/json"})
        with urllib.request.urlopen(request, timeout=180) as reply:
            data = json.load(reply)
        self.calls += 1
        self.seconds += time.time() - start
        self.tokens_in += data.get("prompt_eval_count", 0)
        self.tokens_out += data.get("eval_count", 0)
        return data["message"]
