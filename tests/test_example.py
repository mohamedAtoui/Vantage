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
