# Source-backed records

`data/case_studies/sourced/customer_stories.json` is separate from the 50 inherited
unverified demo records. The default Chroma seeding command loads both files while
preserving their different evidence status. A custom `--json-path` loads only that
file. No embedding database is needed to inspect or render the records offline.

| Record | Primary source | Publication | Accessed |
| --- | --- | --- | --- |
| BBVA | [OpenAI customer story](https://openai.com/index/bbva-2025/) | 2025-11-06 | 2026-11-29 |
| Morgan Stanley | [OpenAI customer story](https://openai.com/index/morgan-stanley/) | Not stated | 2026-11-29 |

These are vendor stories reporting customer experiences, not independent audits.
The BBVA record retains employee time-saving, adoption, and selected workflow-test
claims with their original scopes. The Morgan Stanley record retains the reported
wealth-management advisor-team Assistant adoption claim. Outcomes remain attributed;
we did not reproduce their studies or inspect their underlying measurements.

Morgan Stanley's accessed page did not display a publication date, and no date
metadata was found. The date is explicitly `null` with an explanatory note; it is
not inferred from product launch dates or neighboring stories.

Neither record supplies investment, implementation staffing/duration, ROI,
payback, or a comparable success rating. Those fields stay `null`. Time saved is
not automatically cash saved, and adoption percentages are not ROI or evidence
that a different organization will achieve the same result.

## Offline example

```bash
uv run python -m examples.source_backed_assessment --check
```

[The rendered proposal](source-backed-assessment.md) selects the two records
explicitly, links recommendations to their IDs, and preserves reported outcomes
and dates. It is an authored example, not semantic retrieval or a live assessment.
No financial projection is inserted because this example has no project-specific
cost and benefit inputs. The separate hypothetical financial example uses its own
explicit assumptions rather than borrowing these stories' outcomes.
