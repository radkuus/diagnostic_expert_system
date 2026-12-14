"""Generator of synthetic layered knowledge bases (symptoms -> intermediate facts -> diagnoses)."""

import random
from collections.abc import Callable
from dataclasses import dataclass

from expert.kb import KnowledgeBase, Rule

PRESETS: dict[str, Callable[[int], dict]] = {
    "wide": lambda n: {"depth": 2, "and_deg": (1, 2), "n_goals": max(2, n // 4), "n_base": max(4, n // 4),
                       "n_obs": round(0.7 * max(4, n // 4)), "n_query": 1, "provable": True},
    "many_goals": lambda n: {"depth": 3, "and_deg": (1, 2), "n_goals": max(5, n // 3), "n_base": max(6, n // 5),
                             "n_obs": 3, "n_query": 0, "provable": False},
    "deep": lambda n: {"depth": max(2, n // 3), "and_deg": (1, 1), "n_goals": 1, "n_base": 3,
                       "n_obs": 1, "n_query": 1, "provable": True},
}
PRESET_NAMES: dict[str, str] = {
    "wide": "Szeroka z dystraktorami",
    "many_goals": "Wiele hipotez, mało objawów",
    "deep": "Głęboki łańcuch",
}


@dataclass
class Scenario:
    kb: KnowledgeBase
    initial_facts: list[str]  # sorted; the `facts` argument of both engines
    query_goals: list[str]  # the `goals` argument of both engines


def generate(preset: str, n_rules: int, seed: int, **overrides) -> Scenario:
    """Generate a layered rule base with exactly n_rules rules and a query scenario."""
    p = PRESETS[preset](n_rules)
    unknown = sorted(set(overrides) - set(p))
    if unknown:
        raise ValueError(f"Nieznane parametry generatora: {unknown}")
    p.update(overrides)
    depth, n_goals, n_base = p["depth"], p["n_goals"], p["n_base"]
    rng = random.Random(seed)
    n_derived = min(n_rules, max(n_goals + depth - 1, round(n_rules / 1.3)))
    per_layer, extra = divmod(n_derived - n_goals, depth - 1)
    layers = [[f"obj_{i}" for i in range(1, n_base + 1)]]
    for k in range(1, depth):
        layers.append([f"pos_{k}_{i}" for i in range(1, per_layer + (k <= extra) + 1)])
    layers.append([f"diag_{i}" for i in range(1, n_goals + 1)])
    derived = [(k, f) for k in range(1, depth + 1) for f in layers[k]]
    targets = derived + [rng.choice(derived) for _ in range(n_rules - n_derived)]
    pairs = []
    for k, f in targets:
        m = min(rng.randint(*p["and_deg"]), len(layers[k - 1]))
        pairs.append((tuple(rng.sample(layers[k - 1], m)), f))
    rng.shuffle(pairs)
    rules = [Rule(id=f"R{i}", conditions=conditions, conclusion=f) for i, (conditions, f) in enumerate(pairs, 1)]
    kb = KnowledgeBase(name=f"{preset}, {n_rules} reguł, seed {seed}", rules=rules, goals=list(layers[depth]))
    observed = set(rng.sample(layers[0], min(p["n_obs"], n_base)))
    if p["n_query"] == 0:
        query = list(layers[depth])
    else:
        query = sorted(rng.sample(layers[depth], min(p["n_query"], n_goals)))
    if p["provable"]:
        stack, planted = list(query), set()
        while stack:
            f = stack.pop()
            if f in planted:
                continue
            planted.add(f)
            if f in kb.by_conclusion:
                stack.extend(rng.choice(kb.by_conclusion[f]).conditions)  # random rule, never the first
            else:
                observed.add(f)  # a symptom
    return Scenario(kb=kb, initial_facts=sorted(observed), query_goals=query)
