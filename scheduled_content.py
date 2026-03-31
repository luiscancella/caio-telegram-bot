import json
import logging
from typing import Any
from pathlib import Path

logger = logging.getLogger(__name__)

class ScheduledContentStore:
    """Persistência simples em JSON para agendamentos."""

    def __init__(self, storage_path: Path):
        self.storage_path = storage_path
        self.storage_path.parent.mkdir(parents=True, exist_ok=True)
        if not self.storage_path.exists():
            self.storage_path.write_text("[]", encoding="utf-8")

    def load(self) -> list[dict[str, Any]]:
        try:
            data = json.loads(self.storage_path.read_text(encoding="utf-8"))
            if isinstance(data, list):
                return data
            return []
        except json.JSONDecodeError:
            logger.warning("Arquivo de agendamentos inválido. Reiniciando lista.")
            return []

    def save(self, items: list[dict[str, Any]]) -> None:
        self.storage_path.write_text(
            json.dumps(items, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )

    def add(self, item: dict[str, Any]) -> None:
        items = self.load()
        items.append(item)
        self.save(items)

    def remove(self, post_id: str) -> None:
        items = [item for item in self.load() if item.get("id") != post_id]
        self.save(items)