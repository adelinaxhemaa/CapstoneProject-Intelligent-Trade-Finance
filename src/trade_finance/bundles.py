from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any

import yaml


def _project_root() -> Path:
    return Path(__file__).resolve().parents[2]


def bundles_root() -> Path:
    override = os.environ.get("TF_BUNDLES_DIR")
    if override:
        return Path(override)
    return _project_root() / "data" / "bundles"


class TradeBundle:
    def __init__(self, path: Path) -> None:
        self.path = path
        self.manifest = self._load_manifest()
        self.bundle_id = self.manifest.get("bundle_id", path.name)

    def _load_manifest(self) -> dict[str, Any]:
        manifest_path = self.path / "manifest.yaml"
        with open(manifest_path, encoding="utf-8") as handle:
            return yaml.safe_load(handle) or {}

    @property
    def documents(self) -> list[dict[str, Any]]:
        return self.manifest.get("documents", [])

    def document_path(self, file_name: str) -> Path:
        return self.path / file_name

    def synthetic_data(self, doc_file: str) -> dict[str, Any] | None:
        synthetic_path = self.path / "synthetic.json"
        if not synthetic_path.is_file():
            return None
        with open(synthetic_path, encoding="utf-8") as handle:
            data = json.load(handle)
        return data.get(doc_file)

    @property
    def presentation_date(self) -> str | None:
        return self.manifest.get("presentation_date")

    @property
    def quality_flags(self) -> dict[str, Any]:
        return self.manifest.get("quality_flags", {})

    @property
    def expected_decision(self) -> str | None:
        return self.manifest.get("expected_decision")


def load_bundle(identifier: str) -> TradeBundle:
    candidate = Path(identifier)
    if candidate.is_dir() and (candidate / "manifest.yaml").is_file():
        return TradeBundle(candidate)
    target = bundles_root() / identifier
    if target.is_dir():
        return TradeBundle(target)
    raise FileNotFoundError(f"Bundle not found: {identifier}")


def list_bundles() -> list[str]:
    root = bundles_root()
    if not root.is_dir():
        return []
    names = []
    for child in sorted(root.iterdir()):
        if child.is_dir() and (child / "manifest.yaml").is_file():
            names.append(child.name)
    return names
