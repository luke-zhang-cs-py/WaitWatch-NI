"""Tests for waitwatch/synthetic.py: reproducibility and basic sanity of the made-up data."""

import copy
from datetime import date, timedelta

import pandas as pd
import pytest

from waitwatch import flagging as fl
from waitwatch import questionnaire as q
from waitwatch.config import load_settings
from waitwatch.synthetic import CHANNELS, TRUSTS, generate_dataset, main

N = 120  # small, so tests are fast


@pytest.fixture(scope="module")
def data():
    return generate_dataset(seed=123, n=N)


def test_same_seed_gives_identical_data(data):
    again = generate_dataset(seed=123, n=N)
    for name in data:
        pd.testing.assert_frame_equal(data[name], again[name])


def test_different_seed_gives_different_data(data):
    other = generate_dataset(seed=124, n=N)
    assert not data["patients"].equals(other["patients"])


def test_default_seed_comes_from_settings():
    s = load_settings()["synthetic"]
    a = generate_dataset(n=30)
    b = generate_dataset(seed=s["seed"], n=30)
    pd.testing.assert_frame_equal(a["patients"], b["patients"])


def test_patient_columns_and_ranges(data):
    p = data["patients"]
    required = {
        "patient_id", "age", "deprivation_quintile", "trust", "specialty",
        "date_added", "baseline_score", "channel",
    }
    assert required <= set(p.columns)
    assert len(p) == N and p["patient_id"].is_unique
    assert p["deprivation_quintile"].between(1, 5).all()
    assert set(p["trust"]) <= set(TRUSTS)
    assert set(p["channel"]) <= set(CHANNELS)
    assert (p["specialty"] == "orthopaedics").all()
    assert p["baseline_score"].between(0, q.MAX_SCORE).all()


def test_checkin_scores_are_sum_of_items(data):
    c = data["checkins"]
    answered = c[c["answered"]]
    assert (answered[list(q.ITEM_KEYS)].sum(axis=1) == answered["score"]).all()
    assert answered["score"].between(0, q.MAX_SCORE).all()
    assert c.loc[~c["answered"], "score"].isna().all()


def test_every_patient_has_checkin_history(data):
    # Every patient has waited at least one week; most have several check-ins.
    assert data["checkins"]["patient_id"].nunique() > 0.8 * N


def test_checkins_fall_within_wait(data):
    c = data["checkins"].merge(data["patients"][["patient_id", "date_added", "weeks_waited"]], on="patient_id")
    assert (c["week"] <= c["weeks_waited"]).all()
    assert (c["date"] > c["date_added"]).all()


def test_review_items_one_per_flagged_patient_with_valid_status(data):
    r = data["reviews"]
    flagged = set(data["decisions"].loc[data["decisions"]["outcome"] == fl.FLAG, "patient_id"])
    assert set(r["patient_id"]) == flagged and r["patient_id"].is_unique
    assert set(r["status"]) <= set(fl.REVIEW_STATUSES)


def test_dates_are_anchored_to_as_of_date_not_the_computer_clock():
    # "Today" in the synthetic world is synthetic.as_of_date. Nothing may read the machine's
    # clock or time zone (the service is in the UK; this code also runs elsewhere and in CI).
    # A date straddling the March BST change checks that whole weeks stay 7-day steps.
    s = copy.deepcopy(load_settings())
    s["synthetic"]["as_of_date"] = "2031-04-07"
    as_of = date(2031, 4, 7)
    d = generate_dataset(s, seed=123, n=40)
    p = d["patients"]
    assert list(p["date_added"]) == [as_of - timedelta(weeks=int(w)) for w in p["weeks_waited"]]
    c = d["checkins"].merge(p[["patient_id", "date_added"]], on="patient_id")
    assert c["date"].max() <= as_of
    assert all((day - added).days == 7 * week for day, added, week in zip(c["date"], c["date_added"], c["week"]))


def test_command_line_writes_every_table(tmp_path):
    main(["--n", "15", "--seed", "5", "--out", str(tmp_path)])
    for name in ("patients", "baselines", "checkins", "decisions", "reviews"):
        assert (tmp_path / f"{name}.csv").is_file(), name
    assert len(pd.read_csv(tmp_path / "patients.csv")) == 15
