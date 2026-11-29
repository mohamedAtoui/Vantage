# Vantage

A Python backend for reviewing proposed AI projects. It combines structured
intake, feasibility judgments, case retrieval, three-year financial calculations
and a source-linked assessment report.

**Status:** local prototype. There is no frontend or hosted demo in this repository.
The data includes 50 unverified demo records and two separately attributed
[source-backed customer stories](docs/sources.md). Missing financial metrics stay
unknown; vendor-reported adoption and time savings do not establish ROI.

## Try the offline example

Requires Python 3.11–3.13 and [uv](https://docs.astral.sh/uv/).

```bash
uv sync --extra dev --locked
uv run python -m examples.worked_assessment
uv run python -m examples.source_backed_assessment --check
uv run pytest -q
```

Read the [complete hypothetical assessment](docs/worked-assessment.md). It shows
the inputs, assumptions, conditional recommendation and calculated results.
The [source-linked proposal](docs/source-backed-assessment.md) shows recommendations
with attributed case links and no invented financial figures. Both examples and
the tests run without API keys, embedding downloads, or paid calls.

## How it works

1. An intake node extracts the proposal; technical analysis and retrieval run in parallel.
2. The financial node proposes explicit cost and benefit line items.
3. Python calculates totals, NPV, ROI, annual payback and sensitivity using `Decimal`.
4. A strategy node drafts a recommendation; selected cases retain their source IDs.
5. The report renderer preserves the calculated numbers and links source records.

High-impact or low-confidence recommendations can pause for human review.
Financial estimates remain assumptions, and valid citations still need checking.
See [calculation and evidence rules](docs/method.md) for formulas and limitations.

## Run the local API

The core API starts without the optional retrieval package:

```bash
uv run uvicorn backend.main:app --host 127.0.0.1 --port 8000
```

Open `http://127.0.0.1:8000/docs`. `/health` reports missing setup; `/assess` rejects
requests until a provider key and populated retrieval store are configured.

To enable the paid workflow:

```bash
uv sync --extra dev --extra rag --locked
uv run python data/scripts/seed_chromadb.py
export ANTHROPIC_API_KEY="your-key"
uv run uvicorn backend.main:app --host 127.0.0.1 --port 8000
```

Seeding uses local Chroma storage and may download its default embedding model.
Set `ANTHROPIC_MODEL` to a model available to your account before making requests.
Assessment requests make paid Anthropic calls. No live assessment is included in
this repository's checked-in results.

## Repository

| Path | Purpose |
| --- | --- |
| `backend/agents/` | Typed workflow state, nodes and routing |
| `backend/services/` | Decimal calculations, retrieval and setup checks |
| `data/` | Separate demo/source-backed records and explicit seeding command |
| `examples/` | Reproducible offline assessment |
| `tests/` | Financial, source-provenance, workflow and API checks |
| `docs/` | Worked assessment and methodology |

The API uses in-memory checkpoints. Authentication, durable sessions and an HTTP
review/resume flow are not implemented. Keep it local while developing.
