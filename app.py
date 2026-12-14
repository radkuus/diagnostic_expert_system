"""Streamlit interface: FC/BC diagnostics and benchmark charts."""

from pathlib import Path

import plotly.express as px
import streamlit as st

from expert.benchmark import EXPERIMENTS, METRICS, run_grid, summarize
from expert.engines import ENGINES
from expert.generator import PRESET_NAMES
from expert.kb import load_kb

STRATEGY_NAMES = {"FC": "Wnioskowanie w przód (progresywne)", "BC": "Wnioskowanie wstecz (regresywne)"}
ALL_GOALS = "Wszystkie diagnozy"
LABELS = {"n_rules": "Liczba reguł", "n_query": "Liczba hipotez", "strategy": "Strategia", "preset": "Preset",
          "visited_rules_count": "Odwiedzone reguły", "inference_steps": "Kroki wnioskowania"}


def pretty(fact: str) -> str:
    """Human-readable fact name."""
    return fact.replace("_", " ")


st.set_page_config(page_title="System ekspertowy FC/BC")
st.title("System ekspertowy FC/BC")

kb = load_kb(Path(__file__).parent / "data" / "diagnostic_kb.json")
symptoms = sorted(set(kb.by_condition) - set(kb.by_conclusion))

st.header("Diagnostyka")
chosen = st.multiselect("Objawy", symptoms, format_func=pretty)
hypothesis = st.selectbox("Hipoteza", [ALL_GOALS, *kb.goals], format_func=pretty)
strategy = st.radio("Strategia", list(ENGINES), format_func=STRATEGY_NAMES.get, horizontal=True)
result = ENGINES[strategy](kb, chosen, kb.goals if hypothesis == ALL_GOALS else [hypothesis])

if result.goals_proven:
    st.markdown("\n".join(f"- {pretty(goal)}" for goal in result.goals_proven))
else:
    st.info("Żadna hipoteza nie została potwierdzona.")
col_rules, col_steps = st.columns(2)
col_rules.metric("Odwiedzone reguły", result.visited_rules_count)
col_steps.metric("Kroki wnioskowania", result.inference_steps)
st.write("Odpalone reguły: " + (", ".join(result.fired_rule_ids) or "brak"))

st.header("Benchmark")
if st.button("Uruchom benchmark"):
    with st.spinner("Trwa benchmark..."):
        st.session_state["benchmark"] = {key: run_grid(**spec) for key, spec in EXPERIMENTS.items()}
if "benchmark" in st.session_state:
    for key, df in st.session_state["benchmark"].items():
        params = list(EXPERIMENTS[key]["grid"])
        summary = summarize(df, params).assign(preset=lambda d: d["preset"].map(PRESET_NAMES))
        for metric in METRICS:
            fig = px.line(summary, x=params[0], y=metric, color="strategy", facet_col="preset", markers=True,
                          log_y=True, labels=LABELS, title=f"Eksperyment „{key}”: {LABELS[metric]}")
            st.plotly_chart(fig, key=f"{key}_{metric}")
