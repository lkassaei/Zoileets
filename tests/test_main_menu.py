from app import parse_choice


def test_empty_input():
    assert parse_choice("") == "empty"
    assert parse_choice("   ") == "empty"


def test_quit():
    assert parse_choice("quit") == "quit"


def test_commands_ignore_case():
    assert parse_choice("DIY") == "diy"
    assert parse_choice("Menu") == "menu"


def test_anything_else_is_a_drink():
    assert parse_choice("Caramel Latte") == "drink"
    assert parse_choice("asdfgh") == "drink"