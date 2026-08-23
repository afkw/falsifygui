"""The models package: preset resolution, strict client construction, and the
no-silent-default contract from the model-resolution audit."""

from __future__ import annotations

from pathlib import Path

import pytest

from falsifygui.experiments.config import AgentConfig
from falsifygui.experiments.runner import build_agent
from falsifygui.models import ModelConfig, build_client, resolve_model

MODELS_DIR = Path(__file__).resolve().parents[1] / "configs" / "models"


def test_shipped_presets_all_resolve():
    presets = sorted(p.stem for p in MODELS_DIR.glob("*.yaml"))
    assert {"deepseek-v4-flash", "deepseek-v4-pro", "grok-4.3", "gpt-5.4-mini"} <= set(presets)
    for name in presets:
        config = resolve_model(name)
        assert config.name == name
        assert config.base_url, f"{name}: preset must pin its endpoint"
        assert config.api_key_env, f"{name}: preset must name its key variable"


def test_azure_deployment_name_is_the_request_model():
    config = resolve_model("gpt-5.4-mini")
    # Deployment name differs from the preset id -- the whole reason `model`
    # and `name` are separate fields.
    assert config.request_model == "gpt-5.4-mini-1"


def test_preset_with_overrides():
    config = resolve_model({"preset": "grok-4.3", "temperature": 0.7})
    assert config.request_model == "grok-4.3"
    assert config.temperature == 0.7
    # untouched fields inherited from the preset file
    assert "services.ai.azure.com" in config.base_url


def test_inline_definition_without_preset():
    config = resolve_model({"name": "local-test", "base_url": "http://127.0.0.1:9999/v1"})
    assert config.request_model == "local-test"


def test_unknown_preset_lists_what_exists():
    with pytest.raises(ValueError, match="deepseek-v4-flash"):
        resolve_model("gpt-99")


def test_build_client_fails_loudly_without_key(monkeypatch):
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    with pytest.raises(RuntimeError, match=r"\$OPENAI_API_KEY"):
        build_client(resolve_model("grok-4.3"))


def test_build_client_never_reads_model_env(monkeypatch):
    """The audit's headline contract: MODEL_NAME and OPENAI_BASE_URL in the
    environment must have zero effect on the canonical path."""
    monkeypatch.setenv("OPENAI_API_KEY", "test-key")
    monkeypatch.setenv("MODEL_NAME", "wrong-model-from-env")
    monkeypatch.setenv("OPENAI_BASE_URL", "http://wrong-host.invalid/v1")
    client = build_client(resolve_model("grok-4.3"))
    assert client.model_name == "grok-4.3"
    assert "services.ai.azure.com" in str(client._client.base_url)


def test_temperature_override_beats_preset(monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY", "test-key")
    assert build_client(resolve_model("grok-4.3")).temperature == 0.0
    assert build_client(resolve_model("grok-4.3"), temperature=0.7).temperature == 0.7


def test_explicit_client_requires_a_model_name():
    from falsifygui.agents.llm_agent import OpenAICompatibleClient

    with pytest.raises(RuntimeError, match="model name"):
        OpenAICompatibleClient(api_key="test-key")


def test_build_agent_injects_the_client(monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY", "test-key")
    agent_config = AgentConfig(type="llm", model="deepseek-v4-flash", temperature=None)
    agent = build_agent(agent_config, "baseline", env_spec=None)
    assert agent._client.model_name == "DeepSeek-V4-Flash"
    assert agent._client.temperature == 0.0  # deferred to the preset


def test_agent_temperature_still_wins_when_set(monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY", "test-key")
    agent_config = AgentConfig(type="llm", model={"preset": "grok-4.3"}, temperature=0.7)
    agent = build_agent(agent_config, "baseline", env_spec=None)
    assert agent._client.temperature == 0.7


def test_model_config_is_pure_data():
    """No SDK import, no env read, at resolve time."""
    config = ModelConfig(name="anything")
    assert config.request_model == "anything"


def test_base_url_env_overrides_the_preset_endpoint(monkeypatch):
    """Two people, one preset: the env var swaps the Azure resource without
    editing config files. Empty/unset env falls back to the preset literal."""
    monkeypatch.setenv("OPENAI_API_KEY", "test-key")

    monkeypatch.delenv("FALSIFYGUI_BASE_URL", raising=False)
    client = build_client(resolve_model("grok-4.3"))
    assert "ivanhor2003" in str(client._client.base_url)

    monkeypatch.setenv("FALSIFYGUI_BASE_URL", "https://aaron-resource.services.ai.azure.com/openai/v1")
    client = build_client(resolve_model("grok-4.3"))
    assert "aaron-resource" in str(client._client.base_url)

    monkeypatch.setenv("FALSIFYGUI_BASE_URL", "")
    client = build_client(resolve_model("grok-4.3"))
    assert "ivanhor2003" in str(client._client.base_url)
