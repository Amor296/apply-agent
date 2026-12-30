"""The master profile: every fact the agent is allowed to use (spec rule R1)."""
from __future__ import annotations

import re
from pathlib import Path
from typing import Literal

import yaml
from pydantic import BaseModel, Field, field_validator, model_validator

TODO = "TODO"
Month = str  # "YYYY-MM", "present" or "TODO"
MONTH_RE = re.compile(r"^(\d{4}-(0[1-9]|1[0-2])|present|TODO)$")


def _month(v):
    v = str(v)
    if not MONTH_RE.match(v):
        raise ValueError(f"date must be YYYY-MM, 'present' or TODO, got {v!r}")
    return v


class Dated(BaseModel):
    start: Month = TODO
    end: Month = TODO

    _check_start = field_validator("start", "end", mode="before")(_month)

    @model_validator(mode="after")
    def _order(self):
        if TODO not in (self.start, self.end) and self.end != "present" and self.end < self.start:
            raise ValueError(f"end {self.end} is before start {self.start}")
        return self


class Contact(BaseModel):
    name: str = Field(min_length=2)
    title: str = ""
    email: str
    phone: str = ""
    city: str = ""
    github: str = ""
    linkedin: str = ""
    website: str = ""
    orcid: str = ""

    @field_validator("email")
    @classmethod
    def _email(cls, v):
        if not re.match(r"^[^@\s]+@[^@\s]+\.[a-z]{2,}$", v, re.I):
            raise ValueError(f"not an email: {v!r}")
        return v


class Education(Dated):
    school: str
    degree: str = TODO
    city: str = ""
    status: str = ""
    grade: str = ""
    highlights: list[str] = []


class Experience(Dated):
    role: str
    org: str
    kind: str = ""
    url: str = ""
    tags: list[str] = []
    bullets: list[str] = []


class Project(BaseModel):
    name: str
    url: str = ""
    description: str = ""
    tags: list[str] = []
    languages: list[str] = []   # from GitHub, largest first
    stars: int = 0
    updated: str = ""           # last push, YYYY-MM-DD
    source: Literal["manual", "github"] = "manual"
    team: list[str] = []        # teammates; empty = solo
    my_part: str = ""           # what you did yourself: the only part an output may claim
    bullets: list[str] = []


class Language(BaseModel):
    name: str
    level: Literal["Native", "C2", "C1", "B2", "B1", "A2", "A1"]


class Certificate(BaseModel):
    name: str
    issuer: str = TODO
    note: str = ""


class Preferences(BaseModel):
    locations: list[str] = []   # e.g. [Egypt, Remote]; empty = anywhere
    types: list[str] = []       # e.g. [internship, junior]


class Profile(BaseModel):
    contact: Contact
    preferences: Preferences = Preferences()
    education: list[Education] = []
    experience: list[Experience] = []
    projects: list[Project] = []
    skills: dict[str, list[str]] = {}
    spoken_languages: list[Language] = []
    affiliations: list[str] = []
    certificates: list[Certificate] = []

    def todos(self) -> list[str]:
        """Paths of every field whose value is or contains TODO."""
        out = []

        def walk(v, path):
            if isinstance(v, dict):
                for k, x in v.items():
                    walk(x, f"{path}.{k}" if path else k)
            elif isinstance(v, list):
                for i, x in enumerate(v):
                    walk(x, f"{path}[{i}]")
            elif isinstance(v, str) and TODO in v:
                out.append(path)

        walk(self.model_dump(), "")
        return out

    def facts(self) -> dict[str, set[str]]:
        """What an output may mention: orgs, roles, dates, numbers, skills (rule R1)."""
        orgs = {e.org for e in self.experience} | {e.school for e in self.education} \
            | {p.name for p in self.projects} | {c.issuer for c in self.certificates if c.issuer != TODO}
        roles = {e.role for e in self.experience} | {e.degree for e in self.education if e.degree != TODO}
        dates = {d for x in [*self.experience, *self.education] for d in (x.start, x.end) if d != TODO}
        text = " ".join([*(b for e in self.experience for b in e.bullets),
                         *(b for p in self.projects for b in p.bullets),
                         *(h for e in self.education for h in e.highlights)])
        numbers = set(re.findall(r"\d[\d,.]*\+?", text))
        skills = {s for group in self.skills.values() for s in group} \
            | {lang for p in self.projects for lang in p.languages}
        return {"orgs": orgs, "roles": roles, "dates": dates, "numbers": numbers, "skills": skills}


def load(path: str | Path, github: str | Path | None = None) -> Profile:
    """Load a profile; if a github_projects.yaml exists, add its projects not already listed by hand."""
    path = Path(path)
    profile = Profile.model_validate(yaml.safe_load(path.read_text(encoding="utf-8")))
    gh = Path(github) if github else path.with_name("github_projects.yaml")
    if gh.exists():
        key = lambda name: re.sub(r"[^a-z0-9]", "", name.lower())
        have = {key(p.name) for p in profile.projects} | {key(e.org) for e in profile.experience}
        for item in yaml.safe_load(gh.read_text(encoding="utf-8")) or []:
            if key(item["name"]) not in have:   # already written by hand, as a project or a job
                profile.projects.append(Project.model_validate(item))
    return profile
