"""Frozen-case and user-visible outcomes for the Muse quality gate."""

import importlib.util
from pathlib import Path

import pytest

from app import live_tools, quick_answers


def runner():
    path = Path(__file__).resolve().parents[2] / "evals" / "run_evals.py"
    spec = importlib.util.spec_from_file_location("muse_eval_runner", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_forecast_arabic_follow_up_keeps_western_digits():
    evals = runner()
    case = next(c for c in evals.load_cases() if c["id"] == "contract-forecast-ar-01")
    result = evals.run_case(case, quick_answers, live_tools)
    assert result["ok"], result["problems"]


def test_tip_case_checks_the_dedicated_route_and_answer():
    evals = runner()
    cases = evals.load_cases()
    route = next(c for c in cases if c["id"] == "route-en-tip-01")
    outcome = next(c for c in cases if c["id"] == "contract-tip-en-01")
    for case in (route, outcome):
        result = evals.run_case(case, quick_answers, live_tools)
        assert result["ok"], result["problems"]
    assert "= 6; total 46" in quick_answers.answer(route["input"])


def test_real_cases_have_unique_ids():
    cases = runner().load_cases()
    assert len({c["id"] for c in cases}) == len(cases)


def test_duplicate_ids_are_rejected_across_case_files(tmp_path, monkeypatch):
    evals = runner()
    cases = tmp_path / "cases"
    cases.mkdir()
    row = '{"id":"sample","tier":1,"lang":"ar"}\n'
    (cases / "one.jsonl").write_text(row, encoding="utf-8")
    (cases / "two.jsonl").write_text(row, encoding="utf-8")
    monkeypatch.setattr(evals, "EVALS", tmp_path)
    with pytest.raises(ValueError, match=r"duplicate case id.*sample"):
        evals.load_cases()
