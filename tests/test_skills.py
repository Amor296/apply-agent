from apply_agent.skills import same, score


def test_aliases_and_generic_words():
    assert same("pytorch", "PyTorch")
    assert same("ML", "Machine Learning")
    assert same("Python programming", "Python")
    assert not same("Java", "JavaScript")
    assert not same("R", "Ruby")


def test_score_any_of_groups():
    label = ["SQL", ["Python", "Java", "C++"], "Statistics"]
    s = score([["SQL"], ["Java"], ["Docker"]], label)
    assert s == {"label": 3, "found": 2, "pred": 3, "correct": 2}


def test_score_empty_label_and_prediction():
    assert score([], []) == {"label": 0, "found": 0, "pred": 0, "correct": 0}
    assert score([["Python"]], []) == {"label": 0, "found": 0, "pred": 1, "correct": 0}


def test_title_is_the_first_line():
    from apply_agent.reader import first_line_title
    assert first_line_title("\n[2027] ML Engineer - Berlin\nRoblox\nAbout us") == "[2027] ML Engineer - Berlin"
    assert first_line_title("x" * 300) is None
