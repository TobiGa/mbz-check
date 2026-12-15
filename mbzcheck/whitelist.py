"""Plugins installed on mebis, exported by export_whitelist.php."""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class Whitelist:
    data: dict

    @classmethod
    def load(cls, path: str | Path) -> "Whitelist":
        return cls(json.loads(Path(path).read_text(encoding="utf-8")))

    @property
    def release(self) -> str:
        return self.data["release"]

    @property
    def generated(self) -> str:
        return self.data["generated"]

    @property
    def backup_version(self) -> int:
        return int(self.data["backup_version"])

    @property
    def course_badge_criteria(self) -> set[int]:
        return set(self.data["course_badge_criteria"])

    @property
    def course_badges_enabled(self) -> bool:
        return bool(self.data["course_badges_enabled"])

    def has(self, ptype: str, name: str) -> bool:
        plugin = self.data["plugins"].get(ptype, {}).get(name)
        return bool(plugin and plugin["enabled"])

    def version(self, ptype: str, name: str) -> int | None:
        plugin = self.data["plugins"].get(ptype, {}).get(name)
        return int(plugin["version"]) if plugin else None
