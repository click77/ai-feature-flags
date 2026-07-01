# Colab prototyping notebooks

These notebooks are the design/validation step referenced in the build plan.
Prototype here first (fast iteration, no Docker/Postgres needed), then port
validated logic into the real modules listed next to each notebook.

| Notebook | Prototypes | Ported into |
|---|---|---|
| `01_llm_as_judge_prototyping.ipynb` | Judge prompt design & rubric tuning | `quality_eval/judge.py` |
| `02_rolling_quality_windows.ipynb` | Mean/stddev/P10/trend logic on synthetic series | `quality_eval/rolling_stats.py` |
| `03_canary_statistical_testing.ipynb` | Mann-Whitney significance test on simulated effect sizes | `rollout/canary_analysis.py` |

Open in Colab via: File -> Upload notebook, or push to GitHub and use the
"Open in Colab" badge (`https://colab.research.google.com/github/<user>/<repo>/blob/main/notebooks/<name>.ipynb`).
