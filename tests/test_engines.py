"""Tests of the inference engines on the domain base and small hand-made bases."""

from pathlib import Path

import pytest

from expert.engines import ENGINES
from expert.generator import PRESETS, generate
from expert.kb import KnowledgeBase, Rule, load_kb

KB_PATH = Path(__file__).resolve().parents[1] / "data" / "diagnostic_kb.json"


def _kb(*rules: tuple[str, tuple[str, ...], str]) -> KnowledgeBase:
    return KnowledgeBase(
        name="test",
        rules=[Rule(id=rule_id, conditions=tuple(conds), conclusion=concl) for rule_id, conds, concl in rules],
        goals=[],
    )


@pytest.mark.parametrize(
    ("facts", "expected"),
    [
        (["brak_reakcji_na_wlacznik", "wentylatory_stoja", "kabel_zasilajacy_podlaczony"], ["awaria_zasilacza"]),
        (
            ["niebieski_ekran", "bledy_testu_pamieci", "wysoka_temperatura_procesora"],
            ["uszkodzona_pamiec_ram", "przegrzewanie_procesora"],
        ),
        (["losowe_restarty"], []),
    ],
)
def test_domain_cases(facts: list[str], expected: list[str]) -> None:
    # Arrange
    kb = load_kb(KB_PATH)
    for engine in ENGINES.values():
        # Act
        result = engine(kb, facts, kb.goals)
        single = {goal: engine(kb, facts, [goal]).goals_proven for goal in kb.goals}
        # Assert
        assert sorted(result.goals_proven) == sorted(expected)
        for goal in kb.goals:
            assert single[goal] == ([goal] if goal in expected else [])


@pytest.mark.parametrize("preset", list(PRESETS))
def test_generated_agreement(preset: str) -> None:
    for n in (20, 60, 150):
        for seed in range(5):
            # Arrange
            scenario = generate(preset, n, seed)
            # Act
            results = {
                name: engine(scenario.kb, scenario.initial_facts, scenario.query_goals)
                for name, engine in ENGINES.items()
            }
            # Assert
            assert results["FC"].goals_proven == results["BC"].goals_proven
            if PRESETS[preset](n)["provable"]:
                assert results["FC"].goals_proven == scenario.query_goals


def test_small_cyclic_bases() -> None:
    # Arrange
    kb = _kb(("r1", ("B",), "A"), ("r2", ("C",), "A"), ("r3", ("A",), "B"), ("r4", ("f",), "C"), ("r5", ("B",), "D"))
    loop = _kb(("r1", ("A",), "B"), ("r2", ("B",), "A"))
    for engine in ENGINES.values():
        # Act
        proven = engine(kb, ["f"], ["A", "D"]).goals_proven
        proven_loop = engine(loop, [], ["A", "B"]).goals_proven
        # Assert
        assert proven == ["A", "D"]
        assert proven_loop == []
