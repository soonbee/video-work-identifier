from siselector import UNKNOWN, load_predict, summarize, vote


def results(*pairs):
    return [({"work": {"id": work_id}}, distance) for work_id, distance in pairs]


def test_vote_returns_majority_work():
    r = results(("a", 10), ("a", 12), ("a", 11), ("a", 9), ("b", 40))
    assert vote(r) == "a"


def test_vote_is_unknown_without_a_clear_majority():
    r = results(("a", 10), ("a", 12), ("b", 11), ("b", 9))
    assert vote(r, min_ratio=0.7) is UNKNOWN is None


def test_vote_is_unknown_when_matches_are_too_far():
    r = results(("a", 80), ("a", 90), ("a", 85))
    assert vote(r, max_distance=50) is None
    assert vote(r) == "a"


def test_vote_on_no_results():
    assert vote([]) is None


def test_vote_with_custom_key():
    r = [({"work": {"id": "show", "season": s}}, 1.0) for s in (1, 1, 1, 2)]
    assert vote(r, min_ratio=0.5, key=lambda m: (m["work"]["id"], m["work"]["season"])) == ("show", 1)


def test_summarize_orders_by_count():
    rows = summarize(results(("a", 10), ("b", 20), ("b", 30)))
    assert rows[0] == {"work": "b", "count": 2, "mean_distance": 25}


def test_load_predict(tmp_path):
    plugin = tmp_path / "my_rule.py"
    plugin.write_text("def predict(results):\n    return 'x'\n")
    assert load_predict(plugin)([]) == "x"
