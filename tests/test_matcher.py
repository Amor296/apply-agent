from pathlib import Path

from apply_agent.matcher import match
from apply_agent.profile import load

EX = load(Path(__file__).resolve().parents[1] / "evals" / "profile.example.yaml")


def test_finds_skills_and_evidence():
    m = match(EX, {"required": ["SQL", ["Go", "Python"], "Kubernetes"], "nice": ["Power BI"], "min_degree": "bachelor"})
    assert [r.found for r in m.required] == ["SQL", "Python", ""]
    assert m.missing == ["Kubernetes"]
    assert m.nice[0].found == "Power BI"
    assert m.eligible and m.score == round(100 * (0.8 * 2 / 3 + 0.2))


def test_evidence_from_bullets():
    m = match(EX, {"required": ["Forecasting"]})
    assert m.required[0].evidence.startswith("Alexandria University")


def test_degree_gate():
    m = match(EX, {"required": ["SQL"], "min_degree": "master"})
    assert not m.eligible and m.reasons == ["needs a master degree"]
    assert m.score == 40


def test_no_alias_false_hits():
    m = match(EX, {"required": ["R", "Go", "Java"]})
    assert m.missing == ["R", "Go", "Java"]
