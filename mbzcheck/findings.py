"""A single rule violation found in a backup."""

from __future__ import annotations

from dataclasses import dataclass

from .rules import RULES


@dataclass(frozen=True)
class Finding:
    rule: str
    where: str
    detail: str
    severity_override: str | None = None

    @property
    def severity(self) -> str:
        return self.severity_override or RULES[self.rule].severity
