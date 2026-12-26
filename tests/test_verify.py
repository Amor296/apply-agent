from pathlib import Path

from apply_agent.profile import load
from apply_agent.verify import check_cv, check_text

EX = load(Path(__file__).resolve().parents[1] / "evals" / "profile.example.yaml")


def test_real_numbers_pass_and_invented_fail():
    assert check_text("Built 4 Power BI dashboards and cut a report from 2 days to 3 hours", EX, []) == []
    assert check_text("Built 7 dashboards used by 300 people", EX, []) == [
        "number 7 is not in the profile", "number 300 is not in the profile"]


def test_unbacked_skill_fails():
    probs = check_text("Deployed models with Kubernetes and Python", EX, ["Kubernetes"])
    assert probs == ["skill 'kubernetes' is not backed by the profile"]


def test_skills_section_and_team_label():
    cv = {"skills": ["Python", "Rust"],
          "projects": [{"name": "X", "team": ["A"], "label": "", "bullets": []}]}
    assert check_cv(cv, EX, []) == ["team project X is not labelled as a team project",
                                    "team project X does not start with 'My part:'",
                                    "skills section lists 'Rust', not shown in the candidate's own work"]


def test_team_work_is_not_own_work():
    import copy
    from apply_agent.profile import Project
    p = copy.deepcopy(EX)
    p.projects.append(Project(name="Robot", team=["Mina"], my_part="Built the Arduino hardware",
                              bullets=["Q-Learning agents written in NumPy"]))
    cv = {"summary": "Experienced in Q-Learning.", "skills": ["Q-Learning"],
          "projects": [{"name": "Robot", "team": ["Mina"], "label": "Team project with Mina",
                        "bullets": ["My part: Built the Arduino hardware", "The team wrote Q-Learning agents in NumPy"]}]}
    probs = check_cv(cv, p, ["Q-Learning"])
    assert any("own work" in x and "Experienced" in x for x in probs)      # summary claims the team's skill
    assert any("skills section lists 'Q-Learning'" in x for x in probs)
    assert not any("The team wrote" in x for x in probs)                   # describing the team is fine
