from pathlib import Path

from backend.agents.nodes.report_generator import render_report
from examples.worked_assessment import example_state


def test_committed_worked_example_is_reproducible_offline():
    state = example_state()
    report = render_report(state)
    assert report == Path("docs/worked-assessment.md").read_text()
    assert state["roi_projection"].break_even_months == 24
    assert "hypothetical" in report
    assert "No verified case source" in report


def test_source_linked_example_renders_attribution_without_financial_invention():
    from examples.source_backed_assessment import example_state

    state = example_state()
    rendered = render_report(state)
    assert rendered == Path("docs/source-backed-assessment.md").read_text()
    assert "https://openai.com/index/bbva-2025/" in rendered
    assert "https://openai.com/index/morgan-stanley/" in rendered
    assert "not independently audited" in rendered
    assert "Publication date was not displayed" in rendered
    assert "Financial assumptions" not in rendered
    assert state["benchmark_results"].average_roi is None
    assert state["roi_projection"] is None
