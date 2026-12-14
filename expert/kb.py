"""Shared knowledge representation: Horn rules with conclusion and condition indexes."""

import json
from dataclasses import dataclass, field
from pathlib import Path


@dataclass(frozen=True)
class Rule:
    id: str
    conditions: tuple[str, ...]
    conclusion: str


@dataclass
class KnowledgeBase:
    name: str
    rules: list[Rule]
    goals: list[str]  # diagnoses, in file order
    by_conclusion: dict[str, list[Rule]] = field(init=False, repr=False, compare=False)
    by_condition: dict[str, list[Rule]] = field(init=False, repr=False, compare=False)

    def __post_init__(self) -> None:
        self.by_conclusion, self.by_condition = {}, {}
        for rule in self.rules:
            self.by_conclusion.setdefault(rule.conclusion, []).append(rule)
            for fact in dict.fromkeys(rule.conditions):
                self.by_condition.setdefault(fact, []).append(rule)


def kb_from_dict(data: dict) -> KnowledgeBase:
    """Build a knowledge base from a parsed JSON dictionary."""
    rules = [
        Rule(id=r["id"], conditions=tuple(r["conditions"]), conclusion=r["conclusion"])
        for r in data["rules"]
    ]
    return KnowledgeBase(name=data.get("name", "Baza wiedzy"), rules=rules, goals=list(data["goals"]))


def load_kb(path: str | Path) -> KnowledgeBase:
    """Load a knowledge base from a UTF-8 JSON file."""
    return kb_from_dict(json.loads(Path(path).read_text(encoding="utf-8")))
