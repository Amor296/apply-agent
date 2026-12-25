from apply_agent.github import readme_summary, to_project

README = """<p align="center"><img src="banner.svg"></p>

# Midan

[![Tests](https://img.shields.io/badge/tests-110-blue)](x)

**Midan** is a web platform for assessing and developing football players, built for the [Arabic-speaking](x) football world.

## Run it
```bash
pip install -r requirements.txt
```
"""


def test_readme_summary_skips_noise():
    assert readme_summary(README) == ("Midan is a web platform for assessing and developing football players, "
                                      "built for the Arabic-speaking football world.")


def test_readme_summary_empty_when_nothing_real():
    assert readme_summary("# Title\n\n![x](y)\n") == ""


def test_to_project_keeps_only_github_facts():
    repo = {"name": "grover", "html_url": "https://github.com/u/grover", "description": "Grover search",
            "topics": ["quantum"], "stargazers_count": 3, "pushed_at": "2026-11-02T10:00:00Z"}
    p = to_project(repo, {"Python": 900, "Jupyter Notebook": 5000, "Shell": 10}, README)
    assert p["languages"] == ["Python"]          # notebooks and tiny shares dropped
    assert p["updated"] == "2026-11-02"
    assert p["source"] == "github"
    assert p["bullets"][0].startswith("Midan is a web platform")


def test_profile_merges_github_projects(tmp_path):
    import shutil, yaml
    from apply_agent.profile import load
    from pathlib import Path
    ex = Path(__file__).resolve().parents[1] / "evals" / "profile.example.yaml"
    shutil.copy(ex, tmp_path / "profile.yaml")
    (tmp_path / "github_projects.yaml").write_text(yaml.safe_dump([
        {"name": "bus-delay-predictor", "source": "github"},          # already listed by hand: skipped
        {"name": "nile_retail", "source": "github"},                  # already a job: skipped
        {"name": "weather-api", "languages": ["Go"], "source": "github"}]))
    p = load(tmp_path / "profile.yaml")
    assert [x.name for x in p.projects] == ["Bus Delay Predictor", "weather-api"]
    assert "Go" in p.facts()["skills"]


def test_link_rows_are_not_a_summary():
    md = "[Open the site](a) · [Try it](b) · [Drills](c)\n\nMidan helps football coaches assess and develop their players every week.\n"
    assert readme_summary(md).startswith("Midan helps")


def test_notebooks_count_as_python():
    p = to_project({"name": "x", "html_url": "u"}, {"Jupyter Notebook": 1000}, "")
    assert p["languages"] == ["Python"]
