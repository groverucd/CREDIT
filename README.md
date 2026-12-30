# EquilibrAI

A credit risk app. You enter a loan application, a model estimates the chance of default, and a separate policy turns that into **Approve**, **Conditional** or **Reject**.

- **Exact explanations.** Each reason shown is a term from the model's own sum, not a guess about it.
- **Largest approvable loan.** A binary search finds the biggest loan the same applicant would be approved for.
- **Full history.** Every decision is saved with its inputs, cutoffs and model version, and shown in an admin dashboard.
- **Drift monitoring.** Compares recent applicants with the training data and flags changes.

**Live demo:** https://credit-6wok.onrender.com/ui/ (free hosting, so the first load can take a minute)

> The model is trained on synthetic data. It is a demonstration, not a lending tool.

## How it works

```
web form -> POST /score -> validate -> build features -> model -> policy -> save -> response
                          schemas.py    features.py    model.py  policy.py  db.py

simulate.py -> train.py -> export.py -> models/credit_model.json (loaded by model.py)
```

| File | Job |
| --- | --- |
| `src/api/server.py` | Routes |
| `src/api/schemas.py` | Input rules. Bad input gets a 422 |
| `src/api/ratelimit.py` | Per-visitor request limits |
| `src/ml/features.py` | Raw answers to model features, shared by training and the API |
| `src/ml/simulate.py` | Synthetic applicants |
| `src/ml/train.py` | Trains, compares and selects a model |
| `src/ml/export.py` | Saves the winning model's weights as JSON |
| `src/ml/model.py` | Scores an applicant with plain arithmetic |
| `src/ml/drift.py` | Compares live inputs with training data |
| `src/core/policy.py` | Probability to decision |
| `src/core/reasons.py` | Model effects to plain sentences |
| `src/core/loans.py` | Payments and the largest-loan search |
| `src/db.py`, `migrations/` | Decision history and its schema |
| `web/history.html` | Admin dashboard |

## Results

8,000 test applicants that no model saw during training or selection:

| Model | AUC (higher is better) | Brier score (lower is better) | Calibration error |
| --- | --- | --- | --- |
| **Logistic regression (deployed)** | **0.750** | **0.127** | 1.1% |
| Random Forest, calibrated | 0.744 | 0.127 | 0.7% |
| Random Forest, class-balanced | 0.743 | 0.186 | 23.2% |
| Best possible on this data | 0.754 | 0.125 | 0.5% |

*Calibration error* is the average gap between predicted and actual default rates. "Best possible" scores applicants with the true probabilities that generated the data, so no model can reliably beat it.

- **Why logistic regression?** It had the best Brier score on the validation set. It is also easy to explain and runs without any machine learning library. The simulator is built mostly from additive effects, which favors this kind of model. Real data might not.
- **Why not balance the classes?** Version 1 did. Balancing ranks applicants about as well but inflates every probability, and the policy depends on those probabilities being right.

With the default cutoffs of 10% and 25%, approved test applicants defaulted 6.3% of the time and rejected ones 40.4%.

### Load test

4,000 requests, 20 at a time, on a 2-core machine shared with the load generator:

| | Version 1 | Now |
| --- | --- | --- |
| Requests per second | 57 | 230 |
| 95th percentile response | 450 ms | 210 ms |
| Memory | 367 MB | 105 MB |
| Model file | 97 MB | 5 KB |

The new numbers include a PostgreSQL write on every request. Version 1 saved nothing. Most of the gain comes from exporting the weights to JSON, so the server no longer loads scikit-learn or pandas. A test checks that both give the same probabilities to nine decimal places.

## Run it

```bash
docker compose up --build        # app + PostgreSQL at http://localhost:8000
```

Without Docker (uses a local SQLite file):

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements-dev.txt
uvicorn src.api.server:app --reload
```

```bash
python -m pytest                 # tests
python -m src.ml.train           # retrain, rewrites models/
python scripts/benchmark.py      # load test
```

## API

```bash
curl -X POST http://localhost:8000/score -H "Content-Type: application/json" -d '{
  "monthly_income": 5000, "monthly_debt": 500, "loan_amount": 10000, "term_months": 36,
  "sub_grade": "B1", "revol_util": 30, "delinq_2yrs": 0, "inquiries_6mo": 1,
  "open_accounts": 5, "public_records": 0, "employment_years": 4,
  "home_ownership": "MORTGAGE", "purpose": "car"
}'
```

| Route | Purpose |
| --- | --- |
| `POST /score` | Score an application |
| `GET /decisions` | History, newest first. Needs the `X-Admin-Key` header |
| `GET /decisions/summary` | Counts and average risk by decision. Needs the header |
| `GET /monitoring/drift` | Population stability index for each input. Needs the header |
| `GET /stats` | Public totals, with no applicant details |
| `GET /model_info` | Metrics, cutoffs and model version |
| `POST /api/ai-chat` | Chat assistant that explains credit terms |
| `GET /health` | Health check |

## Settings

| Variable | Default | Meaning |
| --- | --- | --- |
| `DATABASE_URL` | local SQLite file | PostgreSQL connection string |
| `ADMIN_KEY` | empty, history off | Password for the history routes |
| `APPROVE_BELOW`, `REJECT_ABOVE` | `0.10`, `0.25` | Decision cutoffs |
| `CEREBRAS_API_KEY` | empty, chat off | Key for the chat assistant |
| `SHOW_CHAT` | `no` | Set to `yes` to show the chat button |

## Known limits

- Synthetic data says nothing about real borrowers.
- Rate limits live in memory, so they reset on restart and are not shared between servers.
- If the database is down, visitors still get a decision, but it is not recorded and `id` is `null`.
- Migrations run when the app starts. With several servers, they should run once as a separate deploy step.
- The server can only run a logistic regression. If a forest ever wins, training stops and says so.
- The model has not been tested for fairness across groups of people.

## Credit

Version 1 adapted the feature set and preprocessing from [rorodata/credit-scoring-demo](https://github.com/rorodata/credit-scoring-demo). Version 2 replaces that code, but several input fields still follow it and the public Lending Club data it used.
