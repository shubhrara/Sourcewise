# Evaluation results

Sourcewise is checked in two layers.

## 1. Offline: are the Python engines right?

30 cases, 5 for each workflow. The expected answers were worked out from the published
rules before the engine was run, and each case explains its sum in a `why` field. No AI
model is used, so this runs in CI on every pull request.

```bash
python -m evals.run_offline
```

| Workflow | Passed (1 January 2027) |
| --- | --- |
| Supplier evaluation | 5 of 5 |
| Supplier comparison | 5 of 5 |
| RFQ analysis | 5 of 5 |
| Risk assessment | 5 of 5 |
| Negotiation strategy | 5 of 5 |
| Procurement recommendation | 5 of 5 |

These cases show that the code follows its rules. They do not show that the rules
themselves, such as the risk weights, are the best ones.

## 2. Live: does the AI do its job?

**Not run yet, so there are no live numbers to report.** It needs a model key and uses
free-tier quota. To run it:

```bash
SOURCEWISE_LLM_MAX_ATTEMPTS=1 python -m uvicorn backend.main:app --port 8000
python -m evals.run_live        # in a second terminal
```

By default it runs 12 cases twice each, and waits 60 seconds between runs. It saves a
file in `evals/results/` with these numbers:

| Metric | Meaning |
| --- | --- |
| Routing accuracy | The right specialist agent was used |
| Tool-call rate | The AI path produced the result |
| Fallback rate | The Python engine had to take over |
| Argument fidelity | The model passed the user's data on unchanged |
| Complete response rate | The result has every field the engine returns |
| Expected answer rate | The result matches the hand-worked answer |
| Summary faithfulness | Of the summaries written, how many had only real numbers |
| Latency p50 and p95 | Typical and slow response times |

Runs stopped by the quota are counted separately and left out of the rates. Even a full
run is a small sample from one model on one provider, so read the rates as a rough guide.
