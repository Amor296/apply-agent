from pathlib import Path

import pytest
import yaml
from pydantic import ValidationError

from apply_agent.profile import Profile, load

ROOT = Path(__file__).resolve().parents[1]
EXAMPLE = ROOT / "evals" / "profile.example.yaml"
REAL = ROOT / "profile.yaml"  # local only, git-ignored


def example_data():
    return yaml.safe_load(EXAMPLE.read_text(encoding="utf-8"))


def test_example_loads():
    p = load(EXAMPLE)
    assert p.contact.name == "Mona Hassan"
    assert len(p.experience) == 2


@pytest.mark.skipif(not REAL.exists(), reason="real profile is local only")
def test_real_profile_loads():
    p = load(REAL)
    assert p.experience, "the real profile has experience"


def test_todos_found_with_paths():
    assert load(EXAMPLE).todos() == ["contact.linkedin"]


def test_facts_cover_orgs_numbers_skills():
    f = load(EXAMPLE).facts()
    assert {"Nile Retail", "Alexandria University", "Google", "Bus Delay Predictor"} <= f["orgs"]
    assert {"4", "2", "3", "25", "120", "2.4"} <= f["numbers"]
    assert {"Python", "Power BI"} <= f["skills"]
    assert "2025-07" in f["dates"]


@pytest.mark.parametrize("change, message", [
    (lambda d: d["contact"].pop("name"), "name"),
    (lambda d: d["contact"].update(email="not-an-email"), "email"),
    (lambda d: d["experience"][0].update(start="2025-09", end="2025-07"), "before start"),
    (lambda d: d["experience"][0].update(start="July 2025"), "YYYY-MM"),
    (lambda d: d["spoken_languages"][1].update(level="fluent"), "level"),
])
def test_bad_data_rejected(change, message):
    d = example_data()
    change(d)
    with pytest.raises(ValidationError, match=message):
        Profile.model_validate(d)
