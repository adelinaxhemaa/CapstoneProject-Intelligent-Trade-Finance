from pathlib import Path
from datetime import datetime, timezone
import json
import yaml


class IntakeAgent:
    def __init__(self, data_dir="data", runs_dir="runs"):
        self.data_dir = Path(data_dir)
        self.runs_dir = Path(runs_dir)

    def load_manifest(self, bundle_path):
        manifest_path = bundle_path / "manifest.yaml"
        if not manifest_path.exists():
            raise FileNotFoundError(f"manifest.yaml not found in {bundle_path}")

        with manifest_path.open("r", encoding="utf-8") as file:
            return yaml.safe_load(file)

    def next_run_id(self):
        self.runs_dir.mkdir(parents=True, exist_ok=True)
        existing_runs = [p.name for p in self.runs_dir.iterdir() if p.is_dir() and p.name.startswith("run_")]
        run_numbers = []

        for run_name in existing_runs:
            try:
                run_numbers.append(int(run_name.replace("run_", "")))
            except ValueError:
                continue

        next_number = max(run_numbers, default=0) + 1
        return f"run_{next_number:03d}"

    def inspect_documents(self, bundle_path, documents):
        documents_found = []
        missing_documents = []
        document_records = []

        for document in documents:
            file_name = document.get("file")
            file_path = bundle_path / file_name
            exists = file_path.exists()

            if exists:
                documents_found.append(file_name)
            else:
                missing_documents.append(file_name)

            document_records.append({
                "type": document.get("type"),
                "file": file_name,
                "required": document.get("required", True),
                "exists": exists,
                "path": str(file_path)
            })

        return documents_found, missing_documents, document_records

    def run(self, bundle_id):
        bundle_path = self.data_dir / bundle_id
        if not bundle_path.exists():
            raise FileNotFoundError(f"Bundle folder not found: {bundle_path}")

        manifest = self.load_manifest(bundle_path)
        documents = manifest.get("documents", [])
        run_id = self.next_run_id()
        run_path = self.runs_dir / run_id
        run_path.mkdir(parents=True, exist_ok=False)

        documents_found, missing_documents, document_records = self.inspect_documents(bundle_path, documents)

        context_packet = {
            "run_id": run_id,
            "bundle_id": manifest.get("bundle_id", bundle_id),
            "bundle_path": str(bundle_path),
            "created_at": datetime.now(timezone.utc).isoformat(),
            "documents_found": documents_found,
            "missing_documents": missing_documents,
            "documents": document_records,
            "status": "ready" if not missing_documents else "incomplete"
        }

        context_path = run_path / "context_packet.json"
        with context_path.open("w", encoding="utf-8") as file:
            json.dump(context_packet, file, indent=2)

        return context_packet
