"""Comparison history. Only summaries and change records are stored, never the workbooks."""

import json
from pathlib import Path

from App.core.models import ComparisonResult
from App.settings.config import app_home


class HistoryStore:
    def __init__(self, root: Path | None = None):
        self.root = Path(root) if root else app_home() / "history"
        self.results = self.root / "results"
        self.index_path = self.root / "index.json"

    def _ensure(self):
        self.results.mkdir(parents=True, exist_ok=True)

    def list(self) -> list[dict]:
        try:
            data = json.loads(self.index_path.read_text(encoding="utf-8"))
            return data if isinstance(data, list) else []
        except (OSError, ValueError):
            return []

    def add(self, result: ComparisonResult, limit: int = 200) -> None:
        self._ensure()
        entry = {
            "id": result.id, "created": result.created, "before": result.before.name,
            "after": result.after.name, "total_changes": result.summary.get("total_changes", 0),
            "status": result.status, "sheets": result.summary.get("sheets_compared", 0),
        }
        (self.results / f"{result.id}.json").write_text(
            json.dumps(result.to_dict(), ensure_ascii=False), encoding="utf-8")
        entries = [e for e in self.list() if e.get("id") != result.id]
        entries.insert(0, entry)
        for old in entries[limit:]:
            (self.results / f"{old['id']}.json").unlink(missing_ok=True)
        self.index_path.write_text(json.dumps(entries[:limit], indent=1), encoding="utf-8")

    def load(self, comparison_id: str) -> ComparisonResult | None:
        try:
            data = json.loads((self.results / f"{comparison_id}.json").read_text(encoding="utf-8"))
            return ComparisonResult.from_dict(data)
        except (OSError, ValueError, TypeError):
            return None

    def delete(self, comparison_id: str) -> None:
        (self.results / f"{comparison_id}.json").unlink(missing_ok=True)
        entries = [e for e in self.list() if e.get("id") != comparison_id]
        if self.root.exists():
            self.index_path.write_text(json.dumps(entries, indent=1), encoding="utf-8")

    def clear(self) -> None:
        for entry in self.list():
            (self.results / f"{entry['id']}.json").unlink(missing_ok=True)
        self.index_path.unlink(missing_ok=True)
