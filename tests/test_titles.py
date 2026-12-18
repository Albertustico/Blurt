from blurt.titles import heuristic_title


def test_strips_fillers():
    assert heuristic_title("uh so okay call the dentist tomorrow") == "Call the dentist tomorrow"


def test_german_fillers():
    assert heuristic_title("ähm also Zahnarzt anrufen") == "Zahnarzt anrufen"


def test_limits_words():
    assert heuristic_title("one two three four five six seven eight") == "One two three four five six"


def test_trailing_punctuation():
    assert heuristic_title("buy milk.") == "Buy milk"


def test_long_words_get_cut():
    title = heuristic_title("supercalifragilistic " * 6)
    assert len(title) <= 49
    assert title.endswith("…")


def test_empty():
    assert heuristic_title("") == ""
    assert heuristic_title("um uh") == ""
