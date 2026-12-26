"""T3: how well a profile fits a posting, with the evidence for every skill found and the list of what is missing."""
from __future__ import annotations

import re

from pydantic import BaseModel

from .profile import Profile
from .skills import _table, canon, groups, same

DEGREES = {"none": 0, "bachelor": 1, "master": 2, "phd": 3}


class Requirement(BaseModel):
    options: list[str]          # any one of these
    found: str = ""             # the option the profile has
    evidence: str = ""          # where: "skills", or the project/job and the text


class Match(BaseModel):
    score: int                  # 0-100
    eligible: bool
    reasons: list[str] = []     # why not eligible
    required: list[Requirement]
    nice: list[Requirement]

    @property
    def missing(self) -> list[str]:
        return [" / ".join(r.options) for r in self.required if not r.found]


def degree_level(profile: Profile) -> int:
    best = 0
    for e in profile.education:
        d = e.degree.lower()
        best = max(best, 3 if "ph" in d else 2 if re.search(r"\b(m\.?sc|master|mba|meng)\b", d) else 1 if d.strip() not in ("", "todo") else 0)
    return best


def _sources(profile: Profile, own_only: bool = False) -> list[tuple[str, str]]:
    """(where, text) pairs the matcher searches, normalised to lower case with hyphens as spaces.
    own_only: for a team project keep only my_part, so a skill counts only if the candidate did that part."""
    out = [("skills", s) for group in profile.skills.values() for s in group]
    for p in profile.projects:
        if own_only and p.team:
            out += [(p.name, p.my_part)] if p.my_part else []
            continue
        out += [(p.name, x) for x in [*p.languages, *p.tags]]
        out += [(p.name, x) for x in [p.description, p.my_part, *p.bullets] if x]
    for e in profile.experience:
        out += [(f"{e.role}, {e.org}", x) for x in [*e.tags, *e.bullets]]
    for e in profile.education:
        out += [(e.school, x) for x in [e.degree, *e.highlights]]
    return [(w, t.replace("-", " ").lower()) for w, t in out]


def _aliases(skill: str) -> set[str]:
    c = canon(skill)
    return {a for a, target in _table().items() if target == c} | {c, skill.lower()}


def _find(option: str, sources) -> str:
    for where, text in sources:
        if where == "skills" and same(option, text):
            return "skills"
    words = sorted(_aliases(option), key=len, reverse=True)
    for where, text in sources:
        if where != "skills":
            for a in words:
                a = a.replace("-", " ")
                if len(a) >= 2 and re.search(rf"(?<![a-z0-9+#]){re.escape(a)}(?![a-z0-9+#])", text):
                    return f"{where}: {text[:90]}"
    return ""


EGYPT = re.compile(r"\b(egypt|cairo|giza|alexandria|new cairo|6th of october|smart village|maadi|heliopolis|nasr city)\b", re.I)
REMOTE = re.compile(r"\b(remote|anywhere|work from home|wfh)\b", re.I)
# a remote posting tied to a region the candidate is not in ("Remote, US", "Remote - UK")
REGION_LOCK = re.compile(r"\b(us|usa|united states|canada|uk|united kingdom|ireland|india|europe|eu|germany|singapore|luxembourg|"
                         r"[A-Z]{2})\b")


def location_ok(location: str, wanted: list[str]) -> bool:
    """True if a posting's location fits the wanted places (Egypt and/or Remote)."""
    if not wanted or not location:
        return True   # unknown: do not block, the reasons list stays empty
    want = {w.lower() for w in wanted}
    if "egypt" in want and EGYPT.search(location):
        return True
    if "remote" in want and REMOTE.search(location):
        rest = REMOTE.sub("", location)
        locked = REGION_LOCK.search(rest) and not re.search(r"\b(emea|mena|middle east|africa|worldwide|global|anywhere)\b", rest, re.I)
        return not locked
    return False


def match(profile: Profile, posting: dict) -> Match:
    sources = _sources(profile)

    def check(items):
        reqs = []
        for opts in groups(items):
            r = Requirement(options=opts)
            for o in opts:
                if ev := _find(o, sources):
                    r.found, r.evidence = o, ev
                    break
            reqs.append(r)
        return reqs

    req, nice = check(posting.get("required", [])), check(posting.get("nice", []))
    reasons = []
    need = DEGREES.get(posting.get("min_degree", "none"), 0)
    if degree_level(profile) < need:
        reasons.append(f"needs a {posting['min_degree']} degree")
    if not location_ok(posting.get("location", ""), profile.preferences.locations):
        reasons.append(f"location {posting.get('location')} is not in {', '.join(profile.preferences.locations)}")
    cov = lambda rs: sum(bool(r.found) for r in rs) / len(rs) if rs else None
    parts = [(0.8, cov(req)), (0.2, cov(nice))]
    parts = [(w, c) for w, c in parts if c is not None]
    raw = sum(w * c for w, c in parts) / sum(w for w, _ in parts) if parts else 0.5
    score = round(100 * raw * (0.4 if reasons else 1.0))   # not eligible: still shown, ranked low
    return Match(score=score, eligible=not reasons, reasons=reasons, required=req, nice=nice)
