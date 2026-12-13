"""OpenAI-compatible chat client for a hosted model endpoint.

The default target is a Hugging Face Inference Endpoint serving
``huihui-agents-a1-abliterated-wcl``, which exposes the OpenAI REST surface
(``/v1/chat/completions``, ``/v1/models``). Anything else that speaks the same
protocol (vLLM, TGI, llama.cpp server, OpenAI itself) works by overriding the
base URL.

Configuration comes from the environment (``.env`` is loaded by
:mod:`agentflow.config` on startup):

- ``AGENTFLOW_LLM_BASE_URL`` — endpoint root (default: the HF endpoint below)
- ``AGENTFLOW_LLM_MODEL`` — model name sent in the request body
- ``AGENTFLOW_LLM_API_KEY`` / ``HF_TOKEN`` / ``HUGGINGFACEHUB_API_TOKEN`` — bearer token
- ``AGENTFLOW_LLM_TIMEOUT`` / ``AGENTFLOW_LLM_TEMPERATURE``
- ``AGENTFLOW_LLM_MAX_TOKENS`` — output cap; ``0`` (default) sends no cap at all

The client uses the ``openai`` SDK when it is installed and otherwise falls
back to stdlib ``urllib``, so importing this module never requires extra
dependencies. Scale-to-zero endpoints answer 503 while a replica boots, so
retryable statuses are retried with exponential backoff.

Typical use::

    from agentflow.llm import chat_completer
    from agentflow.agent import LLMPlanner

    planner = LLMPlanner(chat_completer())
"""

from __future__ import annotations

import json
import os
import re
import time
import urllib.error
import urllib.request
from dataclasses import dataclass
from typing import Any, Callable, Sequence

DEFAULT_BASE_URL = "https://khty6mbudeanpyim.us-east-2.aws.endpoints.huggingface.cloud"
DEFAULT_MODEL = "huihui-ai/Huihui-Agents-A1-abliterated"
API_KEY_ENV_VARS = (
    "AGENTFLOW_LLM_API_KEY",
    "HF_TOKEN",
    "HUGGINGFACE_API_KEY",
    "HUGGINGFACEHUB_API_TOKEN",
    "OPENAI_API_KEY",
)
RETRY_STATUSES = frozenset({429, 500, 502, 503, 504})
_THINK_RE = re.compile(r"<think>.*?(?:</think>|\Z)", re.DOTALL)
_ORPHAN_THINK_END_RE = re.compile(r"\A.*?</think>", re.DOTALL)

Message = dict[str, str]
Transport = Callable[[str, dict[str, Any], dict[str, str], float], dict[str, Any]]


class LLMError(RuntimeError):
    """Raised when the endpoint cannot be reached or returns an unusable body."""


def _env_float(env: dict[str, str], key: str, default: float) -> float:
    raw = env.get(key, "").strip()
    if not raw:
        return default
    try:
        return float(raw)
    except ValueError as exc:
        raise LLMError(f"{key} must be a number, got {raw!r}") from exc


def _env_int(env: dict[str, str], key: str, default: int) -> int:
    raw = env.get(key, "").strip()
    if not raw:
        return default
    try:
        return int(raw)
    except ValueError as exc:
        raise LLMError(f"{key} must be an integer, got {raw!r}") from exc


@dataclass
class LLMConfig:
    """Connection settings for one OpenAI-compatible endpoint."""

    base_url: str = DEFAULT_BASE_URL
    model: str = DEFAULT_MODEL
    api_key: str = ""
    timeout: float = 600.0
    temperature: float = 0.2
    max_tokens: int = 0  # 0 = no client-side cap; the server decides
    max_retries: int = 4
    retry_backoff: float = 2.0
    strip_reasoning: bool = True

    @classmethod
    def from_env(cls, env: dict[str, str] | None = None, **overrides: Any) -> "LLMConfig":
        """Build a config from environment variables, then apply overrides."""
        env = dict(os.environ if env is None else env)
        api_key = ""
        for name in API_KEY_ENV_VARS:
            api_key = env.get(name, "").strip()
            if api_key:
                break
        cfg = cls(
            base_url=env.get("AGENTFLOW_LLM_BASE_URL", "").strip() or DEFAULT_BASE_URL,
            model=env.get("AGENTFLOW_LLM_MODEL", "").strip() or DEFAULT_MODEL,
            api_key=api_key,
            timeout=_env_float(env, "AGENTFLOW_LLM_TIMEOUT", 600.0),
            temperature=_env_float(env, "AGENTFLOW_LLM_TEMPERATURE", 0.2),
            max_tokens=_env_int(env, "AGENTFLOW_LLM_MAX_TOKENS", 0),
            max_retries=_env_int(env, "AGENTFLOW_LLM_MAX_RETRIES", 4),
            strip_reasoning=env.get("AGENTFLOW_LLM_KEEP_REASONING", "").strip().lower()
            not in ("1", "true", "yes"),
        )
        for key, value in overrides.items():
            if value is None:
                continue
            if not hasattr(cfg, key):
                raise LLMError(f"unknown LLMConfig field {key!r}")
            setattr(cfg, key, value)
        cfg.base_url = cfg.base_url.rstrip("/")
        return cfg

    @property
    def api_base(self) -> str:
        """The ``/v1`` root, tolerating base URLs that already include it."""
        base = self.base_url.rstrip("/")
        return base if base.endswith("/v1") else f"{base}/v1"

    def headers(self) -> dict[str, str]:
        headers = {"Content-Type": "application/json", "Accept": "application/json"}
        if self.api_key:
            headers["Authorization"] = f"Bearer {self.api_key}"
        return headers

    def describe(self) -> str:
        token = "set" if self.api_key else "not set"
        return f"{self.model} @ {self.api_base} (token: {token})"


def _request_json(
    url: str,
    headers: dict[str, str],
    timeout: float,
    payload: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Stdlib HTTP helper: GET when there is no payload, else POST JSON."""
    data = None if payload is None else json.dumps(payload).encode("utf-8")
    request = urllib.request.Request(
        url, data=data, headers=headers, method="GET" if data is None else "POST"
    )
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            body = response.read().decode("utf-8")
    except urllib.error.HTTPError as exc:
        detail = exc.read().decode("utf-8", "replace")[:500]
        raise _http_error(exc.code, detail) from exc
    except urllib.error.URLError as exc:
        raise LLMError(f"cannot reach {url}: {exc.reason}") from exc
    try:
        return json.loads(body)
    except json.JSONDecodeError as exc:
        raise LLMError(f"endpoint returned non-JSON body: {body[:200]!r}") from exc


def _post_json(url: str, payload: dict[str, Any], headers: dict[str, str], timeout: float) -> dict[str, Any]:
    """Stdlib transport matching the :data:`Transport` signature."""
    return _request_json(url, headers, timeout, payload)


class HTTPStatusError(LLMError):
    """An HTTP error carrying the status code so retries can be decided."""

    def __init__(self, status: int, detail: str) -> None:
        super().__init__(f"HTTP {status} from endpoint: {detail}")
        self.status = status
        self.detail = detail


def _http_error(status: int, detail: str) -> HTTPStatusError:
    if status in (401, 403):
        detail = (
            f"{detail} — set AGENTFLOW_LLM_API_KEY (or HF_TOKEN) to a token with "
            "access to the endpoint"
        )
    return HTTPStatusError(status, detail)


def strip_reasoning(text: str) -> str:
    """Drop ``<think>...</think>`` blocks emitted by reasoning models.

    Handles both an unterminated block (token limit hit mid-thought) and the
    vLLM/chat-template case where only the closing ``</think>`` is emitted
    because the opening tag was part of the prompt.
    """
    stripped = _THINK_RE.sub("", text)
    if "</think>" in stripped:
        stripped = _ORPHAN_THINK_END_RE.sub("", stripped)
    stripped = stripped.strip()
    # A reply that is nothing but reasoning (hit max_tokens) is better than nothing.
    return stripped or text.strip()


def _extract_text(body: dict[str, Any]) -> str:
    choices = body.get("choices")
    if not isinstance(choices, list) or not choices:
        raise LLMError(f"response has no choices: {json.dumps(body)[:200]}")
    first = choices[0]
    message = first.get("message") or {}
    content = message.get("content")
    if content is None:
        content = first.get("text")
    if not isinstance(content, str):
        raise LLMError(f"response has no text content: {json.dumps(first)[:200]}")
    return content


class ChatClient:
    """Minimal OpenAI-compatible chat client with retry on cold starts."""

    def __init__(self, config: LLMConfig | None = None, transport: Transport | None = None) -> None:
        self.config = config or LLMConfig.from_env()
        self._transport = transport or _default_transport()
        self._model_resolved = False

    def chat(
        self,
        messages: Sequence[Message],
        *,
        temperature: float | None = None,
        max_tokens: int | None = None,
        stop: Sequence[str] | None = None,
    ) -> str:
        """Send a chat completion request and return the assistant text."""
        cfg = self.config
        payload: dict[str, Any] = {
            "model": cfg.model,
            "messages": [dict(m) for m in messages],
            "temperature": cfg.temperature if temperature is None else temperature,
            "stream": False,
        }
        limit = cfg.max_tokens if max_tokens is None else max_tokens
        if limit > 0:
            payload["max_tokens"] = limit
        if stop:
            payload["stop"] = list(stop)
        url = f"{cfg.api_base}/chat/completions"
        try:
            body = self._send_with_retries(url, payload)
        except HTTPStatusError as exc:
            served = self._served_model_on_404(exc)
            if served is None:
                raise
            cfg.model = payload["model"] = served
            body = self._send_with_retries(url, payload)
        text = _extract_text(body)
        return strip_reasoning(text) if cfg.strip_reasoning else text

    def models(self) -> list[str]:
        """Model ids the endpoint serves (``GET /v1/models``)."""
        cfg = self.config
        body = _request_json(f"{cfg.api_base}/models", cfg.headers(), cfg.timeout)
        data = body.get("data")
        if not isinstance(data, list):
            raise LLMError(f"unexpected /models body: {json.dumps(body)[:200]}")
        return [entry["id"] for entry in data if isinstance(entry, dict) and entry.get("id")]

    def _served_model_on_404(self, exc: HTTPStatusError) -> str | None:
        """Resolve the endpoint's actual model id after a 'model does not exist' 404.

        A dedicated endpoint serves exactly one model under the repo id it was
        deployed from, which rarely matches the friendly endpoint name.
        """
        if exc.status != 404 or self._model_resolved:
            return None
        self._model_resolved = True
        try:
            served = self.models()
        except LLMError:
            return None
        candidate = next((m for m in served if m != self.config.model), None)
        return candidate

    def complete(self, prompt: str, *, system: str | None = None, **kwargs: Any) -> str:
        """Single-turn helper matching the ``complete(prompt) -> str`` seam."""
        messages: list[Message] = []
        if system:
            messages.append({"role": "system", "content": system})
        messages.append({"role": "user", "content": prompt})
        return self.chat(messages, **kwargs)

    def health(self) -> str:
        """Round-trip a tiny prompt; returns the model's reply."""
        return self.complete("Reply with the single word: ok", max_tokens=64, temperature=0.0)

    def _send_with_retries(self, url: str, payload: dict[str, Any]) -> dict[str, Any]:
        cfg = self.config
        delay = 1.0
        last: LLMError | None = None
        for attempt in range(1, max(1, cfg.max_retries) + 1):
            try:
                return self._transport(url, payload, cfg.headers(), cfg.timeout)
            except HTTPStatusError as exc:
                last = exc
                if exc.status not in RETRY_STATUSES:
                    raise
            except LLMError as exc:  # transport/connection failure
                last = exc
            if attempt < max(1, cfg.max_retries):
                time.sleep(delay)
                delay *= cfg.retry_backoff
        raise last or LLMError("request failed")


def _default_transport() -> Transport:
    """Use the ``openai`` SDK when installed, else the stdlib transport.

    ``AGENTFLOW_LLM_TRANSPORT=stdlib`` forces the dependency-free path.
    """
    preference = os.environ.get("AGENTFLOW_LLM_TRANSPORT", "").strip().lower()
    if preference == "stdlib":
        return _post_json
    try:
        from openai import OpenAI  # noqa: F401
    except Exception:
        return _post_json
    return _openai_transport


def _openai_transport(
    url: str, payload: dict[str, Any], headers: dict[str, str], timeout: float
) -> dict[str, Any]:
    from openai import OpenAI
    from openai import OpenAIError

    base_url = url.rsplit("/chat/completions", 1)[0]
    token = headers.get("Authorization", "Bearer ").split(" ", 1)[-1] or "no-key"
    client = OpenAI(base_url=base_url, api_key=token, timeout=timeout, max_retries=0)
    body = {k: v for k, v in payload.items() if k != "stream"}
    try:
        completion = client.chat.completions.create(**body)
    except OpenAIError as exc:
        status = getattr(exc, "status_code", None)
        if isinstance(status, int):
            raise _http_error(status, str(exc)) from exc
        raise LLMError(str(exc)) from exc
    return completion.model_dump()


def chat_completer(
    config: LLMConfig | None = None,
    *,
    system: str | None = None,
    transport: Transport | None = None,
) -> Callable[[str], str]:
    """Return a ``complete(prompt) -> str`` callable for planners and agents."""
    client = ChatClient(config, transport=transport)

    def complete(prompt: str) -> str:
        return client.complete(prompt, system=system)

    return complete
