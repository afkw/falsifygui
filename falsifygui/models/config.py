"""ModelConfig: the declarative half of the models package. No I/O beyond
reading a preset file; no SDK imports; never touches os.environ (the *name*
of the key variable lives here, its value is read at client-build time).
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

import yaml
from pydantic import BaseModel, Field

REPO_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_MODELS_DIR = REPO_ROOT / "configs" / "models"


class ModelConfig(BaseModel):
    """Everything needed to construct a client for one model.

    `name` is the preset's identity (file stem, display name); `model` is the
    string sent in the API request -- on Azure that is the deployment name.
    They usually match; they are separate fields because Azure deployment
    names are chosen by whoever created the deployment (`gpt-5.4-mini-1`).
    """

    name: str
    model: str | None = None
    base_url: str | None = None  # None = provider SDK default endpoint
    # When set and the named env var is non-empty, its value replaces base_url.
    # This is how two people run the same preset against their own Azure
    # resources: presets keep the original literal endpoints as defaults, and
    # a teammate exports e.g. AZURE_CHECKOUT_BASE_URL with their resource's
    # URL -- no preset edit, no fork drift. Resolved at client build time.
    base_url_env: str | None = "FALSIFYGUI_BASE_URL"
    api_key_env: str = "OPENAI_API_KEY"
    api_version: str | None = None  # Azure api-version, when it matters
    temperature: float = 0.0
    response_format: str | None = "json_object"
    # Passed through to the SDK call untouched -- deliberately unvalidated so
    # a provider-specific knob never needs a schema change here.
    extra: dict[str, Any] = Field(default_factory=dict)

    @property
    def request_model(self) -> str:
        return self.model or self.name


def _load_preset(name: str, models_dir: Path) -> dict[str, Any]:
    path = models_dir / f"{name}.yaml"
    if not path.exists():
        available = sorted(p.stem for p in models_dir.glob("*.yaml"))
        raise ValueError(
            f"unknown model preset {name!r}; available in {models_dir}: {available}"
        )
    data = yaml.safe_load(path.read_text()) or {}
    data.setdefault("name", name)
    return data


def resolve_model(
    spec: str | dict[str, Any], models_dir: Path | None = None
) -> ModelConfig:
    """Turn an experiment config's `agent.model` value into a ModelConfig.

    Accepted shapes:
      * "grok-4.3"                        -- a preset name (configs/models/grok-4.3.yaml)
      * {"preset": "grok-4.3", "temperature": 0.7}
                                          -- a preset plus field overrides
      * {"name": ..., "base_url": ...}    -- a fully inline definition
    """
    models_dir = models_dir or DEFAULT_MODELS_DIR
    if isinstance(spec, str):
        return ModelConfig.model_validate(_load_preset(spec, models_dir))
    if isinstance(spec, dict):
        spec = dict(spec)
        preset = spec.pop("preset", None)
        if preset is not None:
            data = _load_preset(str(preset), models_dir)
            data.update(spec)
            return ModelConfig.model_validate(data)
        return ModelConfig.model_validate(spec)
    raise TypeError(f"agent.model must be a string or mapping, got {type(spec).__name__}")
