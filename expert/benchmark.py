"""Benchmark of FC vs BC: experiments, equivalence check, aggregation and CLI."""

import itertools
from pathlib import Path

import pandas as pd

from expert.engines import ENGINES
from expert.generator import generate

METRICS = ["visited_rules_count", "inference_steps"]
EXPERIMENTS: dict[str, dict] = {
    "rozmiar": {"presets": ["wide", "many_goals", "deep"],
                "grid": {"n_rules": [10, 25, 50, 100, 200, 300, 400, 500]}},
    "hipotezy": {"presets": ["many_goals"], "grid": {"n_query": [1, 2, 5, 10, 20, 40, 66]}},
}


def run_grid(presets: list[str], grid: dict[str, list[int]], n_rules: int = 200, seeds: int = 10) -> pd.DataFrame:
    """Run both engines on every generated scenario and return one row per strategy."""
    rows = []
    for preset in presets:
        for combo in itertools.product(*grid.values()):
            values = dict(zip(grid, combo))
            n = values.get("n_rules", n_rules)
            overrides = {k: v for k, v in values.items() if k != "n_rules"}
            for seed in range(seeds):
                scenario = generate(preset, n, seed, **overrides)
                results = {name: engine(scenario.kb, scenario.initial_facts, scenario.query_goals)
                           for name, engine in ENGINES.items()}
                if results["FC"].goals_proven != results["BC"].goals_proven:
                    raise RuntimeError(f"Różne odpowiedzi FC i BC: preset={preset}, {values}, seed={seed}")
                for strategy, result in results.items():
                    rows.append({"preset": preset, **values,
                                 **({} if "n_rules" in values else {"n_rules": n}),
                                 "seed": seed, "strategy": strategy,
                                 "visited_rules_count": result.visited_rules_count,
                                 "inference_steps": result.inference_steps})
    return pd.DataFrame(rows)


def summarize(df: pd.DataFrame, params: list[str]) -> pd.DataFrame:
    """Median of each metric per preset, grid parameters and strategy."""
    return df.groupby(["preset", *params, "strategy"], as_index=False)[METRICS].median()


def main() -> None:
    """Run all experiments, save CSV files to results/ and print the median tables."""
    out_dir = Path(__file__).resolve().parents[1] / "results"
    out_dir.mkdir(exist_ok=True)
    for key, spec in EXPERIMENTS.items():
        df = run_grid(**spec)
        params = list(spec["grid"])
        summary = summarize(df, params)
        df.to_csv(out_dir / f"{key}.csv", index=False, encoding="utf-8")
        summary.to_csv(out_dir / f"{key}_mediany.csv", index=False, encoding="utf-8")
        print(f"\n=== Eksperyment: {key} ===")
        print(summary.pivot_table(index=["preset", *params], columns="strategy", values=METRICS))


if __name__ == "__main__":
    main()
