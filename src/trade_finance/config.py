from __future__ import annotations

import os
from functools import lru_cache
from pathlib import Path
from typing import Any

import yaml


def _project_root() -> Path:
    return Path(__file__).resolve().parents[2]


def config_dir() -> Path:
    override = os.environ.get("TF_CONFIG_DIR")
    if override:
        return Path(override)
    return _project_root() / "config"


def _load_yaml(name: str) -> dict[str, Any]:
    path = config_dir() / name
    with open(path, encoding="utf-8") as handle:
        return yaml.safe_load(handle) or {}


@lru_cache(maxsize=1)
def load_policy() -> dict[str, Any]:
    return _load_yaml("policy.yaml")


@lru_cache(maxsize=1)
def load_ucp_rules() -> dict[str, Any]:
    return _load_yaml("ucp_rules.yaml")


@lru_cache(maxsize=1)
def load_sanctions_lists() -> dict[str, Any]:
    return _load_yaml("sanctions_lists.yaml")


def reload_all() -> None:
    load_policy.cache_clear()
    load_ucp_rules.cache_clear()
    load_sanctions_lists.cache_clear()


def get_policy_value(path: str, default: Any = None) -> Any:
    node: Any = load_policy()
    for part in path.split("."):
        if isinstance(node, dict) and part in node:
            node = node[part]
        else:
            return default
    return node
