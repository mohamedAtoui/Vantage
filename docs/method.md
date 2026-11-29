# Calculation and evidence rules

## Financial calculations

`backend/services/finance.py` calculates every total from validated line items.
The model estimates costs, benefits and assumptions; its proposed totals, ROI,
NPV and payback are ignored. Inputs are finite, nonnegative USD amounts with at
most two decimal places. Arithmetic uses `Decimal` with 28-digit precision and
round-half-up to cents at the output boundary.

For years `t = 1, 2, 3`, let `C_t` and `B_t` be summed cost and benefit inputs:

- NPV = `sum((B_t - C_t) / 1.10**t)`.
- Three-year ROI (%) = `100 * (sum(B_t) - sum(C_t)) / sum(C_t)`.
- Payback = the first year end with incurred costs and nonnegative cumulative
  net flows: 12, 24 or 36 months. Never reached is `null`; zero modeled cost also
  gives `null`. No monthly interpolation or discounted payback is claimed.
- Best sensitivity: costs × 0.8, benefits × 1.2. Worst: costs × 1.2, benefits × 0.8.
  These joint scenarios are not statistical intervals.

All cash flows occur at **year end**, including implementation spend. There is
no time-zero payment or terminal value. This simplifying convention can overstate
NPV when implementation spend actually occurs upfront. ROI is undiscounted;
zero-cost ROI is undefined (`null`). Payback records the first crossing and does
not guarantee subsequent cumulative cash flows stay positive.

The worked example assumes $200,000 cost and $330,000 benefit over three years:
65% ROI, $94,214.88 NPV and payback at the end of Year 2. Benefits are redeployed
hours valued at an assumed labor rate, not observed cash savings. Change inputs
and timing before using the model for a real project. The calculation tests use
independent hand-derived expectations, including zero-cost and never-payback cases.

## Source provenance

The original bundled JSON contains **50 unverified seed records**. Their brand names,
source labels, ROI values and descriptive claims are inherited demo content,
not authenticated publications. They have no source URLs and must not be cited
as measured evidence. The data remains available for retrieval development;
all such records carry `evidence_status: unverified_seed` and a local source path.
Two separately stored OpenAI customer stories retain primary URLs, publication/access
dates where available, attribution, and narrowly scoped reported outcomes; see
[source notes](sources.md). Their financial quantities and success ratings are
`null`, not zero or inferred from adoption/time savings.

Retrieval preserves the original record, source metadata and lists. Selection is
restricted to retrieved IDs. Generated strategy citations are restricted again
to retrieved `verified_source` IDs; unknown and seed IDs are discarded. The report
links accepted IDs to their original source URLs and shows unverified records
only as labelled local references, without repeating their numerical claims.

`verified_source` is a **curator assertion**, not automatic fact-checking. Before
marking a new record verified, check the publication, URL, quantities, outcome
period and applicability. The schema requires an HTTP(S) URL but cannot prove its
contents. Narrative recommendations still need review even when their ID is valid.

Descriptive averages and high/medium rating fractions use only source-backed
records that actually supply the relevant metric. Missing quantities are excluded
from each denominator; `metric_counts` records the separate counts for ROI, ratings,
and timelines. Explicit zero is retained as a value. With no supplied values,
aggregates are `null` and timeline is unreported, even when sources are linked.
These convenience samples are not representative industry success estimates;
source-backed means the page supports an attributed claim, not independently
audited financial evidence. A valid citation does not establish applicability.

## Workflow limits

Intake, technical and financial estimates, and strategy drafting call Anthropic.
Retrieval and final report rendering do not. Confidence fields are subjective.
Technical feasibility uses an explicit weighted heuristic, inversely weighting
complexity and risk; its thresholds are not an empirically calibrated predictor.

The API checks configuration before starting, stores checkpoints in memory and
can pause at human review. It has no authentication, persistent session store or
HTTP resume endpoint. Use the LangGraph app directly to update a paused checkpoint
and resume it. Keep the API on localhost for development. Setup readiness does
not verify key validity, provider availability, embedding download availability,
source quality or the correctness of a future generated assessment.
