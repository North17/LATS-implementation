"""Minimal Ollama chat client (standard library only) with token counting.

Ollama must be running locally. Endpoint: http://localhost:11434 (override with OLLAMA_HOST).
"""
import json
import os
import time
import urllib.error
import urllib.request

OLLAMA_HOST = os.environ.get("OLLAMA_HOST", "http://localhost:11434").rstrip("/")
if not OLLAMA_HOST.startswith("http"):
    OLLAMA_HOST = "http://" + OLLAMA_HOST


class Usage:
    """Global LLM call and token counters, reset per problem."""

    def __init__(self):
        self.reset()

    def reset(self):
        self.calls = 0
        self.prompt_tokens = 0
        self.completion_tokens = 0
        self.seconds = 0.0

    def snapshot(self):
        return {
            "calls": self.calls,
            "prompt_tokens": self.prompt_tokens,
            "completion_tokens": self.completion_tokens,
            "total_tokens": self.prompt_tokens + self.completion_tokens,
            "llm_seconds": round(self.seconds, 2),
        }


usage = Usage()


class LLM:
    def __init__(self, model="qwen2.5-coder:1.5b", num_ctx=4096, max_tokens=768, timeout=300):
        self.model = model
        self.num_ctx = num_ctx
        self.max_tokens = max_tokens
        self.timeout = timeout

    def chat(self, messages, temperature=0.0, max_tokens=None):
        """messages: [{"role": "system" | "user" | "assistant", "content": str}, ...]"""
        body = json.dumps({
            "model": self.model,
            "messages": messages,
            "stream": False,
            "options": {"temperature": temperature, "num_ctx": self.num_ctx,
                        "num_predict": max_tokens or self.max_tokens},
        }).encode("utf-8")
        req = urllib.request.Request(OLLAMA_HOST + "/api/chat", data=body,
                                     headers={"Content-Type": "application/json"})
        t0 = time.time()
        last_err = None
        for attempt in range(4):
            try:
                with urllib.request.urlopen(req, timeout=self.timeout) as resp:
                    data = json.loads(resp.read().decode("utf-8"))
                if "message" not in data:
                    raise RuntimeError(f"Unexpected Ollama reply: {str(data)[:300]}")
                break
            except urllib.error.HTTPError as e:
                last_err = RuntimeError(f"Ollama HTTP {e.code}: {e.read().decode('utf-8', 'replace')[:300]}")
            except (urllib.error.URLError, TimeoutError, ConnectionError, OSError) as e:
                last_err = RuntimeError(f"Could not reach Ollama at {OLLAMA_HOST}. Is it running and is "
                                        f"'{self.model}' pulled? ({type(e).__name__}: {e})")
            except (RuntimeError, ValueError) as e:
                last_err = RuntimeError(f"Bad Ollama response: {e}")
            time.sleep(2 * (attempt + 1))
        else:
            raise last_err
        usage.calls += 1
        usage.prompt_tokens += data.get("prompt_eval_count", 0) or 0
        usage.completion_tokens += data.get("eval_count", 0) or 0
        usage.seconds += time.time() - t0
        return data["message"]["content"]
