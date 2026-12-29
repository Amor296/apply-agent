from apply_agent import daily


def test_retries_when_few_boards_answer(tmp_path, monkeypatch):
    monkeypatch.setattr(daily, "OUT", tmp_path)
    full = [{"company": f"c{i}", "url": str(i)} for i in range(10)]
    calls = iter([full[:2], full])
    jobs = daily.fetch_jobs(get=lambda: next(calls), sleep=lambda s: None, usual=10)
    assert len(jobs) == 10


def test_no_retry_when_boards_answer(tmp_path, monkeypatch):
    monkeypatch.setattr(daily, "OUT", tmp_path)
    n = []
    daily.fetch_jobs(get=lambda: n.append(1) or [{"company": "a", "url": "1"}], sleep=lambda s: None, usual=2)
    assert len(n) == 1


def test_wait_online_gives_up(monkeypatch):
    def down(*a, **k): raise OSError
    monkeypatch.setattr(daily.urllib.request, "urlopen", down)
    slept = []
    assert daily.wait_online(tries=3, pause=5, sleep=slept.append) is False and slept == [5, 5]


def test_done_today(tmp_path):
    from datetime import date
    log = tmp_path / "daily.log"
    assert daily.done_today(log) is False
    log.write_text(f"{date.today()}: 0 jobs on 0 boards, 0 new\n", encoding="utf-8")
    assert daily.done_today(log) is False          # an offline run does not count
    log.write_text(f"{date.today()}: 65 jobs on 11 boards, 0 new\n", encoding="utf-8")
    assert daily.done_today(log) is True
