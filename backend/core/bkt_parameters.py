"""Versioned BKT model configuration, separate from the BKT equations."""

from __future__ import annotations

import json
import math
import os
from dataclasses import dataclass
from pathlib import Path
from types import MappingProxyType
from typing import Any, Mapping


class BKTConfigurationError(ValueError):
    """Raised when the server-side BKT model artifact is invalid."""


@dataclass(frozen=True)
class BKTParameters:
    l0: float
    t: float
    g: float
    s: float

    def as_record(self) -> dict[str, float]:
        return {
            "p_l0": self.l0,
            "p_t": self.t,
            "p_g": self.g,
            "p_s": self.s,
        }


@dataclass(frozen=True)
class BKTModelConfig:
    model_version: str
    training_interactions: int
    global_parameters: BKTParameters
    kc_l0: Mapping[str, float]
    metadata: Mapping[str, Any]

    def parameters_for(self, kc_id: str) -> BKTParameters:
        if not isinstance(kc_id, str) or not kc_id.strip():
            raise BKTConfigurationError("KC identifier must be a non-empty string")
        return BKTParameters(
            l0=self.kc_l0.get(kc_id, self.global_parameters.l0),
            t=self.global_parameters.t,
            g=self.global_parameters.g,
            s=self.global_parameters.s,
        )

    @property
    def kc_specific_count(self) -> int:
        return len(self.kc_l0)


def _unique_object(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    result: dict[str, Any] = {}
    for key, value in pairs:
        if key in result:
            raise BKTConfigurationError(f"Duplicate key in BKT model artifact: {key}")
        result[key] = value
    return result


def _probability(name: str, value: Any) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise BKTConfigurationError(f"{name} must be a numeric probability")
    number = float(value)
    if not math.isfinite(number) or not 0 < number < 1:
        raise BKTConfigurationError(f"{name} must be finite and strictly between 0 and 1")
    return number


def _parameter_set(raw: Any, label: str) -> BKTParameters:
    if not isinstance(raw, dict) or set(raw) != {"L0", "T", "G", "S"}:
        raise BKTConfigurationError(f"{label} must contain exactly L0, T, G, and S")
    return BKTParameters(
        l0=_probability(f"{label}.L0", raw["L0"]),
        t=_probability(f"{label}.T", raw["T"]),
        g=_probability(f"{label}.G", raw["G"]),
        s=_probability(f"{label}.S", raw["S"]),
    )


def load_bkt_model(path: str | Path | None = None) -> BKTModelConfig:
    """Load and validate a model artifact; a relative override is repo-rooted."""
    project_root = Path(__file__).resolve().parents[2]
    configured_path = path or os.getenv("PRIMER_BKT_CONFIG")
    artifact_path = Path(configured_path) if configured_path else (
        project_root / "backend" / "model_artifacts" / "bkt_parameters_v1.json"
    )
    if not artifact_path.is_absolute():
        artifact_path = project_root / artifact_path

    try:
        raw = json.loads(
            artifact_path.read_text(encoding="utf-8"),
            object_pairs_hook=_unique_object,
        )
    except BKTConfigurationError:
        raise
    except (OSError, json.JSONDecodeError) as exc:
        raise BKTConfigurationError(f"Unable to load BKT model artifact at {artifact_path}: {exc}") from exc

    required = {"model_version", "global", "kc_l0", "metadata"}
    if not isinstance(raw, dict) or set(raw) != required:
        raise BKTConfigurationError("BKT model artifact must contain model_version, global, kc_l0, and metadata")
    model_version = raw["model_version"]
    if not isinstance(model_version, str) or not model_version.strip():
        raise BKTConfigurationError("model_version must be a non-empty string")

    global_parameters = _parameter_set(raw["global"], "global")
    metadata = raw["metadata"]
    if not isinstance(metadata, dict):
        raise BKTConfigurationError("metadata must be an object")
    training_interactions = metadata.get("training_interactions")
    if (
        isinstance(training_interactions, bool)
        or not isinstance(training_interactions, int)
        or training_interactions < 0
    ):
        raise BKTConfigurationError("metadata.training_interactions must be a non-negative integer")

    raw_kc_l0 = raw["kc_l0"]
    if not isinstance(raw_kc_l0, dict):
        raise BKTConfigurationError("kc_l0 must be an object keyed by exact KC identifiers")
    kc_l0: dict[str, float] = {}
    for kc_id, value in raw_kc_l0.items():
        if not isinstance(kc_id, str) or not kc_id.strip():
            raise BKTConfigurationError("KC identifiers must be non-empty strings")
        kc_l0[kc_id] = _probability(f"kc_l0[{kc_id}]", value)

    return BKTModelConfig(
        model_version=model_version,
        training_interactions=training_interactions,
        global_parameters=global_parameters,
        kc_l0=MappingProxyType(kc_l0),
        metadata=MappingProxyType(metadata.copy()),
    )


BKT_MODEL = load_bkt_model()
