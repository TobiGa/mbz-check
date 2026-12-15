"""Registry of all checks and the context they run in."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Callable, Iterable

from .backup import Backup
from .findings import Finding
from .whitelist import Whitelist


@dataclass(frozen=True)
class Context:
    backup: Backup
    whitelist: Whitelist
    now: int


Check = Callable[[Context], Iterable[Finding]]
REGISTRY: list[tuple[str, Check]] = []


def check(rule_id: str) -> Callable[[Check], Check]:
    """Register a check; rule_id is blamed if the check itself fails."""
    def register(fn: Check) -> Check:
        REGISTRY.append((rule_id, fn))
        return fn
    return register
