from __future__ import annotations

import json
import os
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from pydantic import BaseModel


def _project_root() -> Path:
    return Path(__file__).resolve().parents[2]


def runs_root() -> Path:
    override = os.environ.get("TF_RUNS_DIR")
    base = Path(override) if override else _project_root() / "runs"
    base.mkdir(parents=True, exist_ok=True)
    return base


class RunContext:
    def __init__(self, bundle_id: str, deterministic: bool = True) -> None:
        self.bundle_id = bundle_id
        self.deterministic = deterministic
        if deterministic:
            self.run_id = f"{bundle_id}"
        else:
            stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S")
            self.run_id = f"{bundle_id}-{stamp}"
        self.dir = runs_root() / self.run_id
        self.dir.mkdir(parents=True, exist_ok=True)
        self._audit: list[str] = []

    def path(self, name: str) -> Path:
        return self.dir / name

    def write_json(self, name: str, payload: Any) -> Path:
        target = self.path(name)
        if isinstance(payload, BaseModel):
            data = payload.model_dump(mode="json")
        else:
            data = payload
        with open(target, "w", encoding="utf-8") as handle:
            json.dump(data, handle, indent=2, ensure_ascii=False, sort_keys=True)
        return target

    def write_text(self, name: str, text: str) -> Path:
        target = self.path(name)
        with open(target, "w", encoding="utf-8") as handle:
            handle.write(text)
        return target

    def log(self, agent: str, message: str) -> None:
        self._audit.append(f"- **{agent}** — {message}")

    def audit_section(self, title: str) -> None:
        self._audit.append(f"\n## {title}\n")

    def finalize_audit(self, header_lines: list[str]) -> Path:
        lines = ["# Trade Finance Examination Audit Log", ""]
        lines.extend(header_lines)
        lines.append("")
        lines.extend(self._audit)
        lines.append("")
        return self.write_text("audit_log.md", "\n".join(lines))
