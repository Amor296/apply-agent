"""T1c: import your GitHub repositories as projects the writer can choose from.

    python -m apply_agent.github Amor296            # public repos -> github_projects.yaml
    GITHUB_TOKEN=... python -m apply_agent.github Amor296 --private Midan --skip test-nti   # add private repos you name, skip others

Only facts GitHub states are kept: name, link, description, topics, languages, stars, last push,
and the first paragraph of the README. Forks and archived repos are skipped.
"""
from __future__ import annotations

import base64
import json
import os
import re
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

import yaml

API = "https://api.github.com"


def get(url: str):
    req = urllib.request.Request(url, headers={"Accept": "application/vnd.github+json",
                                               "User-Agent": "apply-agent"})
    if os.environ.get("GITHUB_TOKEN"):
        req.add_header("Authorization", "Bearer " + os.environ["GITHUB_TOKEN"])
    for attempt in range(4):  # flaky networks: retry with a growing pause
        try:
            with urllib.request.urlopen(req, timeout=20) as r:
                return json.loads(r.read())
        except urllib.error.HTTPError:
            raise
        except OSError:
            if attempt == 3:
                raise
            time.sleep(2 ** attempt)


def readme_summary(markdown: str, limit: int = 300) -> str:
    """First real paragraph of a README: skip headings, badges, images, HTML and code."""
    text = re.sub(r"```.*?```", "", markdown, flags=re.S)
    text = re.sub(r"<[^>]+>", "", text)
    for para in re.split(r"\n\s*\n", text):
        lines = [l.strip() for l in para.splitlines()
                 if l.strip() and not re.match(r"\s*(#|!\[|\[!\[|\||>|[-*+] |\d+\. )", l)]
        para = " ".join(lines)
        linked = sum(len(m) for m in re.findall(r"\[[^\]]*\]\([^)]*\)", para))
        if linked > len(para) / 2:   # a row of links, not a description
            continue
        para = re.sub(r"!?\[([^\]]*)\]\([^)]*\)", r"\1", para)   # links -> their text
        para = re.sub(r"[*_`]", "", para).strip()
        if len(para) >= 40:
            return para if len(para) <= limit else para[:limit].rsplit(" ", 1)[0] + "…"
    return ""


def to_project(repo: dict, languages: dict, readme: str) -> dict:
    languages = dict(languages)
    if "Jupyter Notebook" in languages:   # notebooks are Python work
        languages["Python"] = languages.get("Python", 0) + languages.pop("Jupyter Notebook")
    total = sum(languages.values()) or 1
    langs = [k for k, v in sorted(languages.items(), key=lambda kv: -kv[1])
             if v / total >= 0.05 and k not in {"HTML", "CSS", "Shell", "Dockerfile", "Makefile"}]
    summary = readme_summary(readme)
    return {
        "name": repo["name"],
        "url": repo["html_url"],
        "description": repo.get("description") or "",
        "tags": repo.get("topics", []),
        "languages": langs,
        "stars": repo.get("stargazers_count", 0),
        "updated": (repo.get("pushed_at") or "")[:10],
        "source": "github",
        "bullets": [summary] if summary else [],
    }


def fetch(user: str, private: list[str] = (), skip: list[str] = ()) -> list[dict]:
    repos = get(f"{API}/users/{user}/repos?per_page=100&type=owner&sort=pushed")
    for name in private:
        repos.append(get(f"{API}/repos/{user}/{name}"))
    out = []
    for repo in repos:
        if repo.get("fork") or repo.get("archived") or repo["name"].lower() in {user.lower(), *map(str.lower, skip)}:
            continue
        langs = get(repo["languages_url"])
        try:
            readme = base64.b64decode(get(f"{API}/repos/{repo['full_name']}/readme")["content"]).decode("utf-8", "replace")
        except Exception:
            readme = ""
        project = to_project(repo, langs, readme)
        if project["description"] or project["bullets"]:   # nothing to say about it: leave it out
            out.append(project)
    return out


if __name__ == "__main__":
    args = sys.argv[1:]
    user = args[0]
    def opt(flag):
        if flag not in args:
            return []
        rest = args[args.index(flag) + 1:]
        return [a for a in rest[:next((i for i, a in enumerate(rest) if a.startswith("--")), len(rest))]]
    projects = fetch(user, opt("--private"), opt("--skip"))
    Path("github_projects.yaml").write_text(yaml.safe_dump(projects, allow_unicode=True, sort_keys=False), encoding="utf-8")
    print(f"{len(projects)} projects -> github_projects.yaml")
