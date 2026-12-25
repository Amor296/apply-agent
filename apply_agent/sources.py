"""Public job-board APIs of Egyptian startups and smaller companies. Each returns (title, location, url)."""
from __future__ import annotations

import concurrent.futures as cf
import json
import urllib.request

COMPANIES = """bosta breadfast thndr khazna sylndr nawy rabbit rabbitmart wasoko maxab cartona capiter valu paymob mylo elmenus yodawy chefaa
shezlong vezeeta instabug swvl trella gameball flapkap valify convertedin wuilt zeal lucky sympl halan moneyfellows synapse synapseanalytics
brightskies siware elevatus bluworks taager sprints almentor nagwa orcas klivvr telda paysky dopay rology glamera tagaddod mozare3
homzmart brimore kashat bokra raseedi widebot intixel avidbeam rdi hyperone integrant foodics ejada sumerge itworx robusta appgain
expandcart talentsarena fawry aman waffarha filkhedma dsquares incorta tactful zammit nuvo minly lirten yalla-fel-sekka
cequens buseet bey2ollak siliconwaha nawah codezilla fixedsolutions exceed areeb dxwand getninja axis""".split()


def _get(url):
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "apply-agent", "Accept": "application/json"})
        with urllib.request.urlopen(req, timeout=20) as r:
            return json.loads(r.read())
    except Exception:
        return None


def _board(n: str) -> list[dict]:
    out = []
    d = _get(f"https://apply.workable.com/api/v1/widget/accounts/{n}") or {}
    for j in d.get("jobs") or []:
        out.append({"title": j["title"], "location": f"{j.get('city', '')}, {j.get('country', '')}" + (" (remote)" if j.get("telecommuting") else ""), "url": j.get("url") or j.get("shortlink", "")})
    d = _get(f"https://{n}.recruitee.com/api/offers/") or {}
    for j in d.get("offers") or []:
        out.append({"title": j["title"], "location": j.get("location", "") + (" (remote)" if j.get("remote") else ""), "url": j.get("careers_url", "")})
    d = _get(f"https://{n}.breezy.hr/json")
    for j in d if isinstance(d, list) else []:
        out.append({"title": j["name"], "location": str((j.get("location") or {}).get("name", "")), "url": j.get("url", "")})
    d = _get(f"https://{n}.bamboohr.com/careers/list") or {}
    for j in d.get("result") or []:
        loc = j.get("location") or {}
        out.append({"title": j.get("jobOpeningName", ""), "location": ", ".join(x for x in (loc.get("city"), loc.get("state")) if x) + (" (remote)" if j.get("isRemote") else ""),
                    "url": f"https://{n}.bamboohr.com/careers/{j.get('id')}"})
    d = _get(f"https://api.lever.co/v0/postings/{n}?mode=json")
    for j in d if isinstance(d, list) else []:
        out.append({"title": j["text"], "location": str((j.get("categories") or {}).get("location", "")) + (" (remote)" if j.get("workplaceType") == "remote" else ""), "url": j["hostedUrl"]})
    d = _get(f"https://boards-api.greenhouse.io/v1/boards/{n}/jobs") or {}
    for j in d.get("jobs") or []:
        out.append({"title": j["title"], "location": (j.get("location") or {}).get("name", ""), "url": j["absolute_url"]})
    d = _get(f"https://api.ashbyhq.com/posting-api/job-board/{n}") or {}
    for j in d.get("jobs") or []:
        out.append({"title": j["title"], "location": j.get("location", "") + (" (remote)" if j.get("isRemote") else ""), "url": j.get("jobUrl", "")})
    for j in out:
        j["company"] = n
    return out


def all_jobs(companies=COMPANIES) -> list[dict]:
    with cf.ThreadPoolExecutor(20) as ex:
        return [j for jobs in ex.map(_board, companies) for j in jobs]
