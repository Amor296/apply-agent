"""T2: read a job posting into a structured Posting."""
from __future__ import annotations

from typing import Literal

from pydantic import BaseModel

from .llm import generate_json


class Posting(BaseModel):
    title: str
    company: str = ""
    level: Literal["intern", "junior", "mid", "senior"]
    location: str = ""
    min_degree: Literal["none", "bachelor", "master", "phd"] = "none"
    required: list[list[str]] = []   # each inner list is one requirement; 2+ items = "any one of"
    nice: list[str] = []


SCHEMA = {
    "type": "object",
    "properties": {
        "title": {"type": "string"},
        "company": {"type": "string"},
        "level": {"type": "string", "enum": ["intern", "junior", "mid", "senior"]},
        "location": {"type": "string"},
        "min_degree": {"type": "string", "enum": ["none", "bachelor", "master", "phd"]},
        "required": {"type": "array", "items": {"type": "array", "items": {"type": "string"}}},
        "nice": {"type": "array", "items": {"type": "string"}},
    },
    "required": ["title", "level", "min_degree", "required", "nice"],
}

PROMPT = """You read job postings for a CV tool. Extract only what the posting states. Never add a skill it does not name.

- title: the job title exactly as written.
- level: intern (internships, working student), junior (new grad, early career, entry level, 0-2 years), mid, senior.
- min_degree: the lowest degree the posting accepts ("Bachelor's or Master's" -> bachelor; "Master's or PhD" -> master; not stated -> none).
- required: the skills, tools, methods and abilities the candidate MUST have (requirements, qualifications, "you have", "you are").
  Each requirement is a list. One skill -> ["Python"]. A choice ("Python, Java or C++", "e.g. PyTorch or TensorFlow") -> ["Python", "Java", "C++"].
  An "e.g." list of examples is a choice. A plain list of several things required together -> one entry per skill.
  Use short, standard names: "Python", "SQL", "PyTorch", "Machine Learning", "NLP", "Data Structures", "Communication", "Teamwork", "Research".
  Include required experience as a skill ("experience building full-stack web apps" -> "Full-Stack Development"; "integrating with APIs" -> "APIs";
  "previous software internship" -> "Software Engineering Internship"; "systems that process large volumes of data" -> "Data Processing").
  Include abilities the posting names as required: teamwork or collaboration -> "Teamwork", "Communication", "Problem Solving", "Research",
  using AI tools or AI as a coding partner -> "AI Tools", data analysis -> "Data Analysis".
  Do not list degrees, dates, locations, work authorization, office days or personality words like "curious" or "ambitious".
- nice: skills under "preferred", "preferred but not required", "nice to have", "bonus", "ideally", "desirable". Same naming rules. Empty if none.
  Anything the posting calls preferred or not required goes in nice, never in required.
If the posting names no skills, return empty lists.

POSTING:
"""


def first_line_title(text: str) -> str | None:
    """A pasted posting starts with its title; take it as written instead of trusting the model to copy it."""
    line = next((l.strip() for l in text.splitlines() if l.strip()), "")
    return line if 3 <= len(line) <= 120 else None


def read(text: str) -> Posting:
    posting = Posting.model_validate(generate_json(PROMPT + text, SCHEMA))
    if title := first_line_title(text):
        posting.title = title
    return posting
