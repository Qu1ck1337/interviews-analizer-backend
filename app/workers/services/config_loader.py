from __future__ import annotations

import json
from copy import deepcopy
from pathlib import Path
from typing import Any, Dict, Optional

try:  # pragma: no cover - optional dependency
    import yaml  # type: ignore
except Exception:  # pragma: no cover
    yaml = None  # type: ignore


DEFAULT_CONFIG: Dict[str, Any] = {
    "output_dir": "results",
    "qa_low_threshold": 6.0,
    "study_guide": {"max_qa_hotspots": 20},
    "models": {
        "mistakes": "gemini-2.0-flash",
        "qa": "gemini-2.0-flash",
    },
    "chunking": {
        "mistakes": {
            "enabled": False,
            "chunk_duration_sec": 480,
            "overlap_sec": 20,
            "max_chunks": None,
            "max_issues_hint": None,
        },
        "qa": {
            "enabled": False,
            "chunk_duration_sec": 480,
            "overlap_sec": 20,
            "max_chunks": None,
            "max_items_hint": None,
        },
    },
}


def load_config(path: Optional[str] = None) -> Dict[str, Any]:
    config = deepcopy(DEFAULT_CONFIG)
    candidates: list[Path] = []
    if path:
        candidates.append(Path(path))
    else:
        cwd = Path.cwd()
        candidates.extend(
            [
                cwd / "config.yaml",
                cwd / "config.yml",
                cwd / "config.json",
            ]
        )
    for candidate in candidates:
        data = _read_config_file(candidate)
        if data:
            _deep_update(config, data)
            break
    return config


def _read_config_file(path: Path) -> Dict[str, Any]:
    if not path.is_file():
        return {}
    try:
        if path.suffix.lower() in {".yaml", ".yml"} and yaml is not None:
            with open(path, "r", encoding="utf-8") as handle:
                return yaml.safe_load(handle) or {}
        with open(path, "r", encoding="utf-8") as handle:
            return json.load(handle)
    except Exception:
        return {}


def _deep_update(base: Dict[str, Any], updates: Dict[str, Any]) -> Dict[str, Any]:
    for key, value in updates.items():
        if isinstance(value, dict) and isinstance(base.get(key), dict):
            _deep_update(base[key], value)  # type: ignore[index]
        else:
            base[key] = value
    return base
