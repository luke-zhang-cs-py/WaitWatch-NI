"""Page tests: every Streamlit page runs without raising an exception, plus a few behaviour checks.

Uses Streamlit's built-in AppTest, so no browser or server is needed.
"""

import copy
import sys
from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

from waitwatch import flagging as fl
from waitwatch import simulation
from waitwatch.config import load_settings

APP = Path(__file__).resolve().parents[1] / "app"
PAGES = ["Home.py", *sorted(p.relative_to(APP).as_posix() for p in (APP / "pages").glob("*.py"))]
if str(APP) not in sys.path:
    sys.path.insert(0, str(APP))  # the pages do `import common`, which lives in app/

import common  # noqa: E402


@pytest.mark.parametrize("page", PAGES)
def test_page_runs_without_errors(page):
    at = AppTest.from_file(str(APP / page), default_timeout=120).run()
    assert not at.exception, [e.value for e in at.exception]


def test_practice_dashboard_is_removed():
    # The practice dashboard page was removed: Health check reports is the start page.
    home = (APP / "Home.py").read_text(encoding="utf-8")
    assert not (APP / "overview.py").exists()
    assert "Practice dashboard" not in home
    assert 'st.Page("pages/5_Health_Check_Reports.py", title="Health check reports", icon="📋", default=True)' in home


def test_start_page_is_health_check_reports():
    at = AppTest.from_file(str(APP / "Home.py"), default_timeout=120).run()
    assert not at.exception, [e.value for e in at.exception]
    assert at.title[0].value == "Health check reports"


def has_footer(at: AppTest) -> bool:
    return any('class="gov-footer"' in h.value for h in at.html)


def test_gp_page_keeps_its_footer_when_no_review_items_match():
    # The footer carries the clinical-safety notes and crisis numbers, so it must show even
    # when the filters leave nothing to list. Mark every flag "pending", then ask for "confirmed".
    flagged = common.base_data()["reviews"]["patient_id"]
    at = AppTest.from_file(str(APP / "pages" / "2_GP_Summary.py"), default_timeout=120)
    at.session_state["review_status"] = {pid: fl.REVIEW_PENDING for pid in flagged}
    at.run()
    assert not at.exception and has_footer(at)
    at.selectbox[0].set_value(fl.REVIEW_CONFIRMED).run()
    assert not at.exception, [e.value for e in at.exception]
    assert any(m.value == "No review items match these filters." for m in at.markdown)
    assert has_footer(at)


def test_simulation_headline_never_shows_nan(monkeypatch):
    # The sliders' lowest settings (1,000 patients, 26 weeks, a quarter of the deterioration
    # rate, 1% usual care) can leave usual care noticing nobody, so a median has nothing to
    # measure. The headline boxes must say "—" then, not "nan" / "+nan weeks".
    s = copy.deepcopy(load_settings())
    s["simulation"].update(n_patients=1000, weeks=26, usual_care_weekly_detection_prob=0.01, seed=1)
    s["simulation"]["sensitivity"].update(n_patients=200, deterioration_multipliers=[1.0], response_multipliers=[1.0])
    hazard = s["synthetic"]["weekly_deterioration_hazard_by_quintile"]
    s["synthetic"]["weekly_deterioration_hazard_by_quintile"] = {qn: p * 0.25 for qn, p in hazard.items()}
    monkeypatch.setattr(common, "settings", lambda: s)  # the sliders' defaults
    monkeypatch.setattr(simulation, "load_settings", lambda: s)  # what the simulation itself reads

    at = AppTest.from_file(str(APP / "pages" / "4_Simulation.py"), default_timeout=120).run()
    assert not at.exception, [e.value for e in at.exception]
    shown = {m.label: (m.value, m.delta) for m in at.metric}
    assert shown["Median weeks to notice: OFF"][0] == "—"
    assert not any("nan" in str(part).lower() for pair in shown.values() for part in pair), shown
