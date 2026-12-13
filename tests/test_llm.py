import json
import urllib.error

import pytest

from agentflow.agent import LLMPlanner
from agentflow.llm import (
    DEFAULT_BASE_URL,
    DEFAULT_MODEL,
    ChatClient,
    HTTPStatusError,
    LLMConfig,
    LLMError,
    chat_completer,
)
from agentflow.scaffold import generate_registry
from agentflow.schema import Component, Flow, Spec


def _reply(text):
    return {"choices": [{"message": {"role": "assistant", "content": text}}]}


def _recording_transport(text="ok", calls=None):
    def transport(url, payload, headers, timeout):
        if calls is not None:
            calls.append({"url": url, "payload": payload, "headers": headers, "timeout": timeout})
        return _reply(text)

    return transport


def test_config_defaults_to_hf_endpoint():
    cfg = LLMConfig.from_env(env={})
    assert cfg.base_url == DEFAULT_BASE_URL
    assert cfg.model == DEFAULT_MODEL
    assert cfg.api_base == DEFAULT_BASE_URL + "/v1"
    assert cfg.api_key == ""
    assert "Authorization" not in cfg.headers()


def test_config_reads_env_and_overrides():
    env = {
        "AGENTFLOW_LLM_BASE_URL": "https://example.test/v1/",
        "AGENTFLOW_LLM_MODEL": "other-model",
        "HF_TOKEN": "tok-123",
        "AGENTFLOW_LLM_MAX_TOKENS": "64",
        "AGENTFLOW_LLM_TEMPERATURE": "0.9",
    }
    cfg = LLMConfig.from_env(env=env, model=None)
    assert cfg.api_base == "https://example.test/v1"  # already-/v1 base not doubled
    assert cfg.model == "other-model"
    assert cfg.max_tokens == 64
    assert cfg.temperature == 0.9
    assert cfg.headers()["Authorization"] == "Bearer tok-123"

    overridden = LLMConfig.from_env(env=env, model="explicit")
    assert overridden.model == "explicit"


def test_config_rejects_bad_numbers_and_fields():
    with pytest.raises(LLMError):
        LLMConfig.from_env(env={"AGENTFLOW_LLM_MAX_TOKENS": "many"})
    with pytest.raises(LLMError):
        LLMConfig.from_env(env={}, nonexistent_field=1)


def test_chat_posts_openai_payload():
    calls = []
    client = ChatClient(
        LLMConfig.from_env(env={"AGENTFLOW_LLM_API_KEY": "k"}),
        transport=_recording_transport("hello there", calls),
    )
    assert client.complete("hi", system="be terse") == "hello there"

    call = calls[0]
    assert call["url"] == DEFAULT_BASE_URL + "/v1/chat/completions"
    assert call["payload"]["model"] == DEFAULT_MODEL
    assert call["payload"]["messages"] == [
        {"role": "system", "content": "be terse"},
        {"role": "user", "content": "hi"},
    ]
    assert call["headers"]["Authorization"] == "Bearer k"
    assert "max_tokens" not in call["payload"]  # unbounded output by default


def test_max_tokens_only_sent_when_positive():
    calls = []
    client = ChatClient(LLMConfig.from_env(env={"AGENTFLOW_LLM_MAX_TOKENS": "128"}), transport=_recording_transport("x", calls))
    client.complete("hi")
    assert calls[0]["payload"]["max_tokens"] == 128
    client.complete("hi", max_tokens=0)
    assert "max_tokens" not in calls[1]["payload"]


def test_chat_retries_cold_start_then_succeeds():
    attempts = {"n": 0}

    def transport(url, payload, headers, timeout):
        attempts["n"] += 1
        if attempts["n"] < 3:
            raise HTTPStatusError(503, "initializing")
        return _reply("warm")

    cfg = LLMConfig.from_env(env={}, retry_backoff=0.0)
    client = ChatClient(cfg, transport=transport)
    assert client.complete("hi") == "warm"
    assert attempts["n"] == 3


def test_chat_does_not_retry_auth_errors():
    attempts = {"n": 0}

    def transport(url, payload, headers, timeout):
        attempts["n"] += 1
        raise HTTPStatusError(401, "unauthorized")

    client = ChatClient(LLMConfig.from_env(env={}), transport=transport)
    with pytest.raises(HTTPStatusError):
        client.complete("hi")
    assert attempts["n"] == 1


def test_chat_rejects_unusable_body():
    def transport(url, payload, headers, timeout):
        return {"error": "nope"}

    client = ChatClient(LLMConfig.from_env(env={}), transport=transport)
    with pytest.raises(LLMError):
        client.complete("hi")


def test_chat_recovers_from_wrong_model_name(monkeypatch):
    from agentflow import llm as llm_module

    served = "huihui-ai/Huihui-Agents-A1-abliterated"
    calls = []

    def transport(url, payload, headers, timeout):
        calls.append(payload["model"])
        if payload["model"] != served:
            raise HTTPStatusError(404, "The model `x` does not exist.")
        return _reply("recovered")

    monkeypatch.setattr(
        llm_module, "_request_json", lambda url, headers, timeout, payload=None: {
            "data": [{"id": served}]
        }
    )
    cfg = LLMConfig.from_env(env={}, model="friendly-endpoint-name")
    client = ChatClient(cfg, transport=transport)
    assert client.complete("hi") == "recovered"
    assert calls == ["friendly-endpoint-name", served]
    assert client.config.model == served  # resolved once, reused afterwards


def test_models_lists_endpoint_ids(monkeypatch):
    from agentflow import llm as llm_module

    monkeypatch.setattr(
        llm_module,
        "_request_json",
        lambda url, headers, timeout, payload=None: {"data": [{"id": "a"}, {"id": "b"}]},
    )
    assert ChatClient(LLMConfig.from_env(env={}), transport=_recording_transport()).models() == ["a", "b"]


def test_reasoning_blocks_are_stripped():
    from agentflow.llm import strip_reasoning

    assert strip_reasoning("<think>hmm</think>\n\nok") == "ok"
    assert strip_reasoning("<think>truncated mid thought") == "<think>truncated mid thought"
    assert strip_reasoning("reasoning without an opening tag\n</think>\n\nanswer") == "answer"

    client = ChatClient(
        LLMConfig.from_env(env={}), transport=_recording_transport("<think>plan</think>SCAN")
    )
    assert client.complete("go") == "SCAN"

    keep = ChatClient(
        LLMConfig.from_env(env={"AGENTFLOW_LLM_KEEP_REASONING": "1"}),
        transport=_recording_transport("<think>plan</think>SCAN"),
    )
    assert keep.complete("go") == "<think>plan</think>SCAN"


def test_completer_drives_llm_planner():
    spec = Spec()
    for name in ("SCAN", "ANALYZE", "REPORT"):
        spec.add_component(Component(name=name))
    spec.add_flow(Flow(name="security_scan", stages=["SCAN", "ANALYZE", "REPORT"]))

    complete = chat_completer(
        LLMConfig.from_env(env={}), transport=_recording_transport("SCAN\nBOGUS\nANALYZE\n")
    )
    plan = LLMPlanner(complete).plan("scan", spec, generate_registry(spec))
    assert plan == ["SCAN", "ANALYZE"]


def test_stdlib_transport_maps_http_and_json_errors(monkeypatch):
    from agentflow import llm as llm_module

    class FakeResponse:
        def __init__(self, body):
            self._body = body

        def read(self):
            return self._body

        def __enter__(self):
            return self

        def __exit__(self, *exc):
            return False

    def ok(request, timeout=None):
        assert json.loads(request.data)["model"] == DEFAULT_MODEL
        return FakeResponse(json.dumps(_reply("fine")).encode())

    monkeypatch.setattr(llm_module.urllib.request, "urlopen", ok)
    body = llm_module._post_json(  # noqa: SLF001 - transport under test
        DEFAULT_BASE_URL + "/v1/chat/completions", {"model": DEFAULT_MODEL}, {}, 5.0
    )
    assert body["choices"][0]["message"]["content"] == "fine"

    def unauthorized(request, timeout=None):
        raise urllib.error.HTTPError(request.full_url, 403, "Forbidden", {}, None)

    monkeypatch.setattr(llm_module.urllib.request, "urlopen", unauthorized)
    with pytest.raises(HTTPStatusError) as excinfo:
        llm_module._post_json("https://x.test/v1/chat/completions", {}, {}, 5.0)
    assert excinfo.value.status == 403
    assert "AGENTFLOW_LLM_API_KEY" in str(excinfo.value)

    def unreachable(request, timeout=None):
        raise urllib.error.URLError("no route")

    monkeypatch.setattr(llm_module.urllib.request, "urlopen", unreachable)
    with pytest.raises(LLMError):
        llm_module._post_json("https://x.test/v1/chat/completions", {}, {}, 5.0)


def test_cli_llm_command_prints_reply(monkeypatch, capsys):
    from agentflow import cli

    monkeypatch.setattr(cli, "ChatClient", lambda cfg: _FakeClient(cfg))
    code = cli.main(["llm", "hello", "--json"])
    out = json.loads(capsys.readouterr().out)
    assert code == 0
    assert out["response"] == "stubbed"
    assert out["model"] == DEFAULT_MODEL


class _FakeClient:
    def __init__(self, cfg):
        self.config = cfg

    def complete(self, prompt, system=None):
        return "stubbed"
