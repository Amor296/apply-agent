"""Skill names: one canonical form, so "pytorch", "Torch" and "PyTorch" compare equal."""
from __future__ import annotations

import re
from functools import lru_cache
from pathlib import Path

import yaml

ALIASES = Path(__file__).resolve().parents[1] / "evals" / "skills.yaml"


def _norm(s: str) -> str:
    return re.sub(r"[^a-z0-9+#/]+", " ", s.lower()).strip()


@lru_cache
def _table() -> dict[str, str]:
    data = yaml.safe_load(ALIASES.read_text(encoding="utf-8")) or {}
    t = {}
    for canon, aliases in data.items():
        for a in [canon, *aliases]:
            t[_norm(a)] = _norm(canon)
    return t


def canon(s: str) -> str:
    n = _norm(s)
    return _table().get(n, n)


def same(a: str, b: str) -> bool:
    """Equal after aliases, or one is the other plus generic words ("Python programming" ~ "Python")."""
    a, b = canon(a), canon(b)
    if a == b:
        return True
    short, long = sorted((a, b), key=len)
    return len(short) >= 3 and re.search(rf"(^| ){re.escape(short)}( |$)", long) is not None \
        and len(long.split()) - len(short.split()) <= 2


def groups(items) -> list[list[str]]:
    """Label items are a skill or a list of alternatives; make every item a list."""
    return [i if isinstance(i, list) else [i] for i in items]


def score(pred_required: list[list[str]], label_required) -> dict:
    """Recall: label requirements with at least one alternative found. Precision: predicted skills found in the label."""
    lab = groups(label_required)
    flat_pred = [s for g in pred_required for s in g]
    flat_lab = [s for g in lab for s in g]
    hit = sum(any(same(p, s) for p in flat_pred for s in g) for g in lab)
    ok = sum(any(same(p, s) for s in flat_lab) for p in flat_pred)
    return {"label": len(lab), "found": hit, "pred": len(flat_pred), "correct": ok}
