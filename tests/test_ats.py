from pathlib import Path

import pytest

from apply_agent.ats import check
from apply_agent.profile import load
from apply_agent.render import to_docx, to_pdf
from apply_agent.writer import generic

EX = load(Path(__file__).resolve().parents[1] / "evals" / "profile.example.yaml")


@pytest.mark.parametrize("render, ext", [(to_docx, "docx"), (to_pdf, "pdf")])
def test_round_trip_keeps_everything(tmp_path, render, ext):
    cv = generic(EX)
    f = render(cv, tmp_path / f"cv.{ext}")
    r = check(f, cv, {"required": ["SQL", "Python", "Kubernetes"]})
    total = r["sections"].split("/")[1]
    assert r["sections"] == f"{total}/{total}" and r["sections_in_order"]
    assert r["content"].split("/")[0] == r["content"].split("/")[1], r["lost_lines"]
    assert r["email"]
    assert abs(r["coverage"] - 2 / 3) < 1e-9
