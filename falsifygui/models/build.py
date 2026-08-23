"""Client construction from a ModelConfig. The only function in the codebase
that is allowed to read an API key from the environment."""

from __future__ import annotations

import os

from falsifygui.agents.llm_agent import LLMClient, OpenAICompatibleClient

from .config import ModelConfig


def build_client(config: ModelConfig, temperature: float | None = None) -> LLMClient:
    """Build the client for `config`, failing loudly on anything unresolved.

    `temperature` overrides the model config's own default -- the replicate
    machinery sets it per arm (0.0 deterministic baseline, sampled otherwise).
    """
    api_key = os.environ.get(config.api_key_env)
    if not api_key:
        raise RuntimeError(
            f"model {config.name!r} needs an API key in ${config.api_key_env}, "
            "which is unset. Put it in .env or export it -- there is no fallback."
        )
    base_url = config.base_url
    if config.base_url_env:
        base_url = os.environ.get(config.base_url_env) or base_url
    return OpenAICompatibleClient(
        model_name=config.request_model,
        temperature=config.temperature if temperature is None else temperature,
        api_key=api_key,
        base_url=base_url,
        api_version=config.api_version,
    )
