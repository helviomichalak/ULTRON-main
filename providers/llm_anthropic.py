"""
Anthropic Claude, spoken to through its own Messages API.

WHY A SEPARATE FILE AND NOT A CATALOG ROW IN llm_openai.py
    Every other hosted model this app supports serves /v1/chat/completions, so
    it is a base URL and a key. Claude does not: its native API is /v1/messages,
    with a different body (the system prompt is a top-level field, max_tokens
    is mandatory), different tool shapes (`tool_use` / `tool_result` blocks
    instead of `tool_calls` and role "tool"), a different stream (typed SSE
    events instead of `choices[0].delta`) and different headers (`x-api-key`
    and `anthropic-version` instead of a Bearer token).

    Anthropic does publish an OpenAI-compatibility endpoint, but it is a
    convenience layer: tool calling, images and error messages are weaker
    through it. A voice assistant that drives the desktop lives on tool calls,
    so this file talks to the real API.

THE DIRECTION OF THE CONTRACT
    Same rule as the rest of this folder: the new thing adapts to the old thing.
    The pipeline engine, the task brain and core/gemini.py's ladder all hand an
    LLM provider OpenAI-shaped messages and OpenAI-shaped tools, and read back
    {"text"} / {"tool_calls"} events. This provider accepts exactly that and
    translates at the edge, so `caps["tool_format"]` stays "openai" and nothing
    outside this file needs to know Claude is on the other end.

NO NEW DEPENDENCY
    httpx only — already present because google-genai depends on it. The
    `anthropic` SDK is deliberately not required.
"""
from __future__ import annotations

import base64
import json
import re
from importlib.util import find_spec
from typing import Any, AsyncIterator, Optional

from .base import DEFAULT_CAPS, Field, FunctionCall

DEFAULT_BASE = "https://api.anthropic.com/v1"
API_VERSION = "2023-06-01"

# Offered before LIST has been pressed. LIST replaces these with whatever the
# account can actually use, so a model released next month needs no code change.
MODELS = (
    "claude-haiku-5-5",     # quickest first word — the right default for voice
    "claude-sonnet-5-5",
    "claude-opus-5-5",
)
DEFAULT_MODEL = MODELS[0]

# Claude requires max_tokens. Spoken replies are short; tasks and code are not.
DEFAULT_MAX_TOKENS = 4096

_ID_OK = re.compile(r"[^a-zA-Z0-9_-]")


# ─────────────────────────────────────────────────────────────────────────────
#  OpenAI shapes -> Anthropic shapes
# ─────────────────────────────────────────────────────────────────────────────
def _safe_id(raw: str, fallback: str) -> str:
    """Anthropic tool ids must match ^[a-zA-Z0-9_-]+$. Ids produced by another
    provider earlier in the same history (the user can switch mid-session) may
    not, so they are cleaned the same way on both the call and its result."""
    cleaned = _ID_OK.sub("_", str(raw or ""))
    return cleaned or fallback


def _image_block(url: str) -> Optional[dict]:
    """An OpenAI `image_url` (always a data URI in this app) -> an image block."""
    if not url:
        return None
    if url.startswith("data:"):
        head, _, data = url.partition(",")
        mime = head[5:].split(";")[0] or "image/png"
        return {"type": "image",
                "source": {"type": "base64", "media_type": mime, "data": data}}
    return {"type": "image", "source": {"type": "url", "url": url}}


def _content_blocks(content: Any) -> list[dict]:
    """An OpenAI message `content` (string or list of parts) -> content blocks.

    Empty text is dropped: the Messages API rejects an empty text block, and
    the pipeline does send `content: None` / "" on assistant turns that were
    nothing but a tool call."""
    if content is None:
        return []
    if isinstance(content, str):
        return [{"type": "text", "text": content}] if content.strip() else []
    out: list[dict] = []
    for part in content:
        if isinstance(part, str):
            if part.strip():
                out.append({"type": "text", "text": part})
            continue
        if not isinstance(part, dict):
            continue
        kind = part.get("type")
        if kind == "text" and str(part.get("text") or "").strip():
            out.append({"type": "text", "text": part["text"]})
        elif kind == "image_url":
            img = part.get("image_url") or {}
            block = _image_block(img.get("url") if isinstance(img, dict) else str(img))
            if block:
                out.append(block)
        elif "inline_data" in part:
            # Gemini-shaped part that reached here directly.
            blob = part["inline_data"]
            data = blob.get("data")
            if isinstance(data, bytes):
                data = base64.b64encode(data).decode("ascii")
            out.append({"type": "image", "source": {
                "type": "base64",
                "media_type": blob.get("mime_type") or "image/png",
                "data": data}})
    return out


def to_anthropic_messages(messages: list[dict]) -> tuple[str, list[dict]]:
    """OpenAI chat messages -> (system prompt, Anthropic messages).

    Three things the Messages API insists on that chat/completions does not:
      * system text is not a message;
      * a tool result is a `tool_result` block inside a USER turn, right after
        the assistant turn that asked for it;
      * roles alternate — two user turns in a row (a tool result followed by a
        typed message, say) must be merged into one.
    """
    system_parts: list[str] = []
    out: list[dict] = []

    def push(role: str, blocks: list[dict]) -> None:
        if not blocks:
            return
        if out and out[-1]["role"] == role:
            out[-1]["content"].extend(blocks)
        else:
            out.append({"role": role, "content": list(blocks)})

    for m in messages or []:
        role = m.get("role")
        if role == "system":
            text = m.get("content")
            if isinstance(text, list):
                text = "\n".join(p.get("text", "") for p in text
                                 if isinstance(p, dict))
            if text and str(text).strip():
                system_parts.append(str(text))
        elif role == "user":
            push("user", _content_blocks(m.get("content")))
        elif role == "assistant":
            blocks = _content_blocks(m.get("content"))
            for i, tc in enumerate(m.get("tool_calls") or []):
                fn = tc.get("function") or {}
                raw = fn.get("arguments") or "{}"
                try:
                    args = json.loads(raw) if isinstance(raw, str) else dict(raw)
                except Exception:
                    args = {}
                if not isinstance(args, dict):
                    args = {"value": args}
                blocks.append({"type": "tool_use",
                               "id": _safe_id(tc.get("id"), f"call_{i}"),
                               "name": fn.get("name") or "unknown",
                               "input": args})
            push("assistant", blocks)
        elif role == "tool":
            result = m.get("content")
            if not isinstance(result, str):
                result = json.dumps(result, ensure_ascii=False, default=str)
            push("user", [{"type": "tool_result",
                           "tool_use_id": _safe_id(m.get("tool_call_id"),
                                                   m.get("name") or "call_0"),
                           "content": result or "(no output)"}])

    # The first turn must come from the user.
    if out and out[0]["role"] != "user":
        out.insert(0, {"role": "user", "content": [{"type": "text", "text": "(continue)"}]})
    if not out:
        out = [{"role": "user", "content": [{"type": "text", "text": "(continue)"}]}]
    return "\n\n".join(system_parts), out


def to_anthropic_tools(tools: list[dict] | None) -> list[dict]:
    """OpenAI `{"type": "function", "function": {...}}` -> Anthropic tools."""
    out = []
    for t in tools or []:
        fn = t.get("function") if isinstance(t, dict) and "function" in t else t
        if not isinstance(fn, dict) or not fn.get("name"):
            continue
        schema = fn.get("parameters") or {}
        if not isinstance(schema, dict) or schema.get("type") != "object":
            schema = {"type": "object", "properties": {}}
        out.append({"name": fn["name"],
                    "description": fn.get("description") or "",
                    "input_schema": schema})
    return out


def _calls_from(blocks: dict[int, dict]) -> list[FunctionCall]:
    calls = []
    for idx in sorted(blocks):
        b = blocks[idx]
        raw = (b.get("json") or "").strip()
        args = b.get("input") or {}
        if raw:
            try:
                args = json.loads(raw)
            except Exception:
                args = {}
        if not isinstance(args, dict):
            args = {"value": args}
        calls.append(FunctionCall(id=b.get("id") or f"call_{idx}",
                                  name=b.get("name") or "", args=args))
    return [c for c in calls if c.name]


# ─────────────────────────────────────────────────────────────────────────────
#  The provider
# ─────────────────────────────────────────────────────────────────────────────
class AnthropicLLM:
    """Claude through /v1/messages, presenting the same face as OpenAICompatLLM."""

    def __init__(self, cfg: dict):
        import httpx  # inside the factory path — never at module scope

        self._httpx = httpx
        base = (cfg.get("base_url") or DEFAULT_BASE).strip().rstrip("/")
        if not base.endswith("/v1"):
            base += "/v1"
        self.base = base
        self.model = (cfg.get("model") or DEFAULT_MODEL).strip()
        self.key = (cfg.get("api_key") or "").strip()
        self.timeout = float(cfg.get("timeout") or 60.0)
        try:
            self.max_tokens = int(str(cfg.get("max_tokens") or "").strip() or 0) \
                or DEFAULT_MAX_TOKENS
        except ValueError:
            self.max_tokens = DEFAULT_MAX_TOKENS

        self.caps = dict(DEFAULT_CAPS)
        self.caps.update({
            "tools": bool(cfg.get("tools", True)),
            # The rest of the app hands this provider OpenAI-shaped tools and
            # messages; translation happens here. See the module docstring.
            "tool_format": "openai",
            # Every current Claude model reads images.
            "vision": str(cfg.get("vision", "1")).strip().lower() not in ("", "0", "false", "no"),
            "max_tools": None,
            "max_tool_chars": None,
        })

    # -- request -----------------------------------------------------------
    def _headers(self) -> dict:
        return {"content-type": "application/json",
                "x-api-key": self.key,
                "anthropic-version": API_VERSION}

    def _body(self, messages: list[dict], tools: list[dict] | None,
              stream: bool, temperature: float | None) -> dict:
        system, msgs = to_anthropic_messages(messages)
        body: dict[str, Any] = {"model": self.model, "max_tokens": self.max_tokens,
                                "messages": msgs, "stream": stream}
        if system:
            body["system"] = system
        if tools and self.caps["tools"]:
            converted = to_anthropic_tools(tools)
            if converted:
                body["tools"] = converted
                body["tool_choice"] = {"type": "auto"}
        if temperature is not None:
            body["temperature"] = max(0.0, min(1.0, float(temperature)))
        return body

    # -- one-shot, synchronous: core/gemini.py's ladder and the task brain ---
    def complete(self, messages: list[dict], tools: list[dict] | None = None,
                 *, timeout: float | None = None,
                 temperature: float | None = None) -> tuple[str, list[FunctionCall]]:
        try:
            with self._httpx.Client(timeout=timeout or self.timeout) as cl:
                r = cl.post(f"{self.base}/messages", headers=self._headers(),
                            json=self._body(messages, tools, False, temperature))
                if r.status_code >= 400:
                    raise RuntimeError(f"{r.status_code} {_terse(r.text)}")
                data = r.json()
        except Exception as e:
            raise _with_address(e, self.base) from None

        texts: list[str] = []
        blocks: dict[int, dict] = {}
        for i, b in enumerate(data.get("content") or []):
            if b.get("type") == "text":
                texts.append(b.get("text") or "")
            elif b.get("type") == "tool_use":
                blocks[i] = {"id": b.get("id"), "name": b.get("name"),
                             "input": b.get("input") or {}}
        return "".join(texts), _calls_from(blocks)

    # -- streaming, async: the pipeline engine ------------------------------
    async def chat(self, messages: list[dict], tools: list[dict] | None = None,
                   *, stream: bool = True,
                   temperature: float | None = None) -> AsyncIterator[dict]:
        """Yields {"text": ...} as it arrives and one {"tool_calls": [...]} at
        the end — the same events OpenAICompatLLM.chat yields."""
        body = self._body(messages, tools, stream, temperature)
        async with self._httpx.AsyncClient(timeout=self.timeout) as cl:
            if not stream:
                r = await cl.post(f"{self.base}/messages",
                                  headers=self._headers(), json=body)
                if r.status_code >= 400:
                    raise RuntimeError(f"{r.status_code} {_terse(r.text)}")
                blocks: dict[int, dict] = {}
                for i, b in enumerate(r.json().get("content") or []):
                    if b.get("type") == "text" and b.get("text"):
                        yield {"text": b["text"]}
                    elif b.get("type") == "tool_use":
                        blocks[i] = {"id": b.get("id"), "name": b.get("name"),
                                     "input": b.get("input") or {}}
                calls = _calls_from(blocks)
                if calls:
                    yield {"tool_calls": calls}
                return

            blocks = {}
            async with cl.stream("POST", f"{self.base}/messages",
                                 headers=self._headers(), json=body) as r:
                if r.status_code >= 400:
                    raw = (await r.aread()).decode("utf-8", "replace")
                    raise RuntimeError(f"{r.status_code} {_terse(raw)}")
                async for line in r.aiter_lines():
                    if not line.startswith("data:"):
                        continue
                    try:
                        ev = json.loads(line[5:].strip())
                    except Exception:
                        continue
                    kind = ev.get("type")
                    if kind == "content_block_start":
                        cb = ev.get("content_block") or {}
                        if cb.get("type") == "tool_use":
                            blocks[ev.get("index", 0)] = {
                                "id": cb.get("id"), "name": cb.get("name"),
                                "input": cb.get("input") or {}, "json": ""}
                    elif kind == "content_block_delta":
                        d = ev.get("delta") or {}
                        if d.get("type") == "text_delta" and d.get("text"):
                            yield {"text": d["text"]}
                        elif d.get("type") == "input_json_delta":
                            slot = blocks.get(ev.get("index", 0))
                            if slot is not None:
                                slot["json"] += d.get("partial_json") or ""
                        # thinking deltas are never spoken
                    elif kind == "error":
                        err = ev.get("error") or {}
                        raise RuntimeError(f"{err.get('type', 'error')}: "
                                           f"{err.get('message', '')}")
                    elif kind == "message_stop":
                        break

            calls = _calls_from(blocks)
            if calls:
                yield {"tool_calls": calls}

    # -- for the settings panel ---------------------------------------------
    def models(self, timeout: float = 8.0) -> list[str]:
        with self._httpx.Client(timeout=timeout) as cl:
            r = cl.get(f"{self.base}/models", headers=self._headers(),
                       params={"limit": 100})
            r.raise_for_status()
            rows = r.json().get("data") or []
        found = sorted({str(m.get("id")) for m in rows if m.get("id")})
        return found or list(MODELS)

    _PIXEL = ("iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNk"
              "YPhfDwAChwGA60e6kgAAAABJRU5ErkJggg==")

    def can_see(self, timeout: float = 25.0) -> bool:
        try:
            self.complete([{"role": "user", "content": [
                {"type": "text", "text": "Reply with one word: ok"},
                {"type": "image_url",
                 "image_url": {"url": f"data:image/png;base64,{self._PIXEL}"}},
            ]}], timeout=timeout)
            return True
        except Exception:
            return False

    def ensure_vision_known(self, save=None) -> bool:
        # Claude models are multimodal; no round trip needed at session start.
        return bool(self.caps.get("vision"))

    def probe(self, check_vision: bool = True) -> tuple[bool, str]:
        if not self.key:
            return False, "No API key — create one at console.anthropic.com."
        if not self.model:
            return False, "No model chosen."
        import time
        t0 = time.monotonic()
        try:
            self.complete([{"role": "user", "content": "Reply with the single word: ok"}],
                          timeout=20.0)
        except Exception as e:
            msg = str(e)
            if "401" in msg or "authentication" in msg.lower():
                return False, "Anthropic refused the key."
            if "404" in msg or "not_found" in msg:
                return False, f"No model called '{self.model}' on this account."
            if "429" in msg:
                return False, "Rate limited or out of credit — check console.anthropic.com."
            return False, _terse(msg, 90)
        took = time.monotonic() - t0
        note = ""
        if check_vision:
            seen = self.can_see()
            self.caps["vision"] = seen
            note = "  |  can see images" if seen else "  |  text only"
        return True, f"Answered in {took:.2f}s{note}"


def _with_address(exc: Exception, base: str) -> Exception:
    text = " ".join(str(exc).split())
    if base and base not in text:
        text = f"{text} (at {base})" if text else f"could not reach {base}"
    try:
        return type(exc)(text)
    except Exception:
        return RuntimeError(f"{type(exc).__name__}: {text}")


def _terse(text: str, limit: int = 160) -> str:
    text = " ".join((text or "").split())
    try:
        obj = json.loads(text)
        if isinstance(obj, dict):
            err = obj.get("error", obj)
            text = str(err.get("message") or err) if isinstance(err, dict) else str(err)
    except Exception:
        pass
    return text[:limit] + ("..." if len(text) > limit else "")


def _make(cfg: dict) -> AnthropicLLM:
    return AnthropicLLM(cfg)


PROVIDER = {
    "id": "anthropic",
    "kind": "llm",
    "label": "Anthropic Claude",
    "hint": "cloud · needs a key from console.anthropic.com",
    "requires": ("httpx",),
    "install": "httpx",
    "needs": (
        Field("api_key", "API key", kind="secret", required=True,
              hint="console.anthropic.com → API Keys"),
        Field("model", "Model", kind="choice", choices=MODELS,
              default=DEFAULT_MODEL,
              hint="Haiku answers fastest; press REFRESH to list every model"),
        Field("max_tokens", "Max reply tokens", kind="number",
              default=DEFAULT_MAX_TOKENS, required=False, advanced=True,
              hint="Upper limit on one answer's length"),
        Field("base_url", "Address", kind="text", default=DEFAULT_BASE,
              required=False, advanced=True,
              hint="Leave as is unless you use a proxy or gateway"),
        Field("vision", "Can see images", kind="bool", default=True,
              required=False, advanced=True,
              hint="Every current Claude model can"),
    ),
    "caps": {"tools": True, "tool_format": "openai", "vision": True},
    "factory": _make,
}


def available() -> bool:
    return all(find_spec(m) is not None for m in PROVIDER["requires"])
