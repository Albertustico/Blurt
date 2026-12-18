from blurt.hotkey import display, is_valid, parse


def test_default():
    assert parse("ctrl+shift+space") == (0x2 | 0x4, 0x20)


def test_letters_and_function_keys():
    assert parse("alt+shift+n") == (0x1 | 0x4, ord("N"))
    assert parse("ctrl+alt+f12")[1] == 0x7B


def test_case_and_spaces():
    assert parse(" Ctrl + Shift + Space ") == parse("ctrl+shift+space")


def test_invalid():
    assert not is_valid("ctrl+shift")
    assert not is_valid("space")
    assert not is_valid("ctrl+ä")


def test_display():
    assert display("ctrl+shift+space") == "Ctrl+Shift+Space"
    assert display("alt+shift+n") == "Alt+Shift+N"
