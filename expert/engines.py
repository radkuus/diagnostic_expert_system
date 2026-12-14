"""Inference engines: forward chaining (FC) with an agenda and backward chaining (BC) with failure memory."""

from collections import deque
from dataclasses import dataclass, field

from expert.kb import KnowledgeBase


@dataclass
class InferenceResult:
    strategy: str  # "FC" or "BC"
    goals_proven: list[str] = field(default_factory=list)  # in the order of `goals`
    final_facts: set[str] = field(default_factory=set)  # working memory at the end
    visited_rules_count: int = 0
    inference_steps: int = 0
    fired_rule_ids: list[str] = field(default_factory=list)


def forward_chain(kb: KnowledgeBase, facts: list[str], goals: list[str]) -> InferenceResult:
    """Data-driven inference with counters of unsatisfied premises (PL-FC-ENTAILS)."""
    result = InferenceResult(strategy="FC")
    known = set(facts)
    remaining = {id(rule): len(set(rule.conditions)) for rule in kb.rules}
    queue = deque(sorted(known))

    def done() -> bool:
        return all(goal in known for goal in goals)

    while queue and not done():
        fact = queue.popleft()
        for rule in kb.by_condition.get(fact, []):
            result.visited_rules_count += 1  # METRIC
            remaining[id(rule)] -= 1
            if remaining[id(rule)] == 0:
                result.fired_rule_ids.append(rule.id)
                if rule.conclusion not in known:
                    known.add(rule.conclusion)
                    result.inference_steps += 1  # METRIC
                    queue.append(rule.conclusion)
                    if done():
                        break
    result.goals_proven = [goal for goal in goals if goal in known]
    result.final_facts = known
    return result


def backward_chain(kb: KnowledgeBase, facts: list[str], goals: list[str]) -> InferenceResult:
    """Goal-driven inference with cycle detection and cycle-safe failure memory."""
    result = InferenceResult(strategy="BC")
    known = set(facts)
    failed: set[str] = set()
    on_path: set[str] = set()
    cycle_cuts = 0

    def prove(fact: str) -> bool:
        nonlocal cycle_cuts
        if fact in known:
            return True
        if fact in failed:
            return False
        if fact in on_path:
            cycle_cuts += 1
            return False
        result.inference_steps += 1  # METRIC
        on_path.add(fact)
        cuts_before = cycle_cuts
        for rule in kb.by_conclusion.get(fact, []):
            result.visited_rules_count += 1  # METRIC
            proven = True
            for condition in rule.conditions:
                if not prove(condition):
                    proven = False
                    break
            if proven:
                on_path.remove(fact)
                known.add(fact)
                result.fired_rule_ids.append(rule.id)
                return True
        on_path.remove(fact)
        if cycle_cuts == cuts_before:
            failed.add(fact)
        return False

    result.goals_proven = [goal for goal in goals if prove(goal)]
    result.final_facts = known
    return result


ENGINES = {"FC": forward_chain, "BC": backward_chain}
