
from models import User, Drink
from app import (
    ask_number,
    choose_option,
    find_drink_name,
    verify_username,
    login,
    order_drink,
    main_menu
)


# Helper functions

def create_test_user(session, username, password="password"):
    user = User(username=username, password=password)
    session.add(user)
    session.commit()
    return user


def create_test_drink(session, name, size="M"):
    drink = Drink(
        name=name,
        temperature="hot",
        size=size,
        milk=None,
        is_default_milk=True,
        is_custom=False
    )
    session.add(drink)
    session.commit()
    return drink


# NUMBERED INPUT TESTS

def test_ask_number_valid_input(monkeypatch):
    monkeypatch.setattr("builtins.input", lambda _: "2")

    result = ask_number("Choose an option: ", 1, 5)

    assert result == 2


def test_ask_number_rejects_non_number(monkeypatch, capsys):
    answers = iter(["hello", "3"])
    monkeypatch.setattr("builtins.input", lambda _: next(answers))

    result = ask_number("Choose an option: ", 1, 5)

    assert result == 3
    assert "Please type a number from 1 to 5" in capsys.readouterr().out


def test_ask_number_rejects_number_out_of_range(monkeypatch, capsys):
    answers = iter(["0", "6", "2"])
    monkeypatch.setattr("builtins.input", lambda _: next(answers))

    result = ask_number("Choose an option: ", 1, 5)

    assert result == 2
    assert capsys.readouterr().out.count(
        "Please type a number from 1 to 5"
    ) == 2


def test_choose_option_returns_selected_option(monkeypatch):
    monkeypatch.setattr("builtins.input", lambda _: "2")

    result = choose_option(
        "Choose a size:",
        ["S", "M", "L"],
        allow_none=False
    )

    assert result == "M"


def test_choose_option_can_select_none(monkeypatch):
    monkeypatch.setattr("builtins.input", lambda _: "3")

    result = choose_option(
        "Choose milk:",
        ["2%", "oat"],
        allow_none=True
    )

    assert result is None


# CASE-INSENSITIVE DRINK NAME TESTS

def test_find_drink_name_lowercase(session):
    drink = create_test_drink(session, "Latte")

    result = find_drink_name(session, "latte")

    assert result.id == drink.id


def test_find_drink_name_uppercase(session):
    drink = create_test_drink(session, "Latte")

    result = find_drink_name(session, "LATTE")

    assert result.id == drink.id


def test_find_drink_name_mixed_case(session):
    drink = create_test_drink(session, "Latte")

    result = find_drink_name(session, "lAtTe")

    assert result.id == drink.id


def test_find_drink_name_strips_whitespace(session):
    drink = create_test_drink(session, "Latte")

    result = find_drink_name(session, "  LATTE  ")

    assert result.id == drink.id


def test_find_drink_name_nonexistent(session):
    result = find_drink_name(session, "Fake Drink")

    assert result is None

# NUMBERED ORDERING TESTS

def test_order_drink_selects_size_by_number(session, monkeypatch, capsys):
    user = create_test_user(session, "Lily")

    create_test_drink(session, "Latte", "S")
    create_test_drink(session, "Latte", "M")
    create_test_drink(session, "Latte", "L")

    drink = session.query(Drink).filter_by(
        name="Latte",
        size="S"
    ).first()

    # Select the second size, M
    monkeypatch.setattr("builtins.input", lambda _: "2")

    # Avoid testing nutrition calculations here
    monkeypatch.setattr("app.print_nutrition", lambda session, drink: None)

    order_drink(session, user, drink)

    output = capsys.readouterr().out

    assert "1. L" in output
    assert "2. M" in output
    assert "3. S" in output
    assert "Ordering Latte in a M!" in output


# MAIN MENU TESTS

def test_main_menu_quit_by_number(monkeypatch, capsys):
    monkeypatch.setattr("builtins.input", lambda _: "5")

    main_menu(None)

    output = capsys.readouterr().out

    assert "5. Quit" in output
    assert "Bye!" in output


def test_main_menu_rejects_non_number(monkeypatch, capsys):
    answers = iter(["hello", "5"])
    monkeypatch.setattr("builtins.input", lambda _: next(answers))

    main_menu(None)

    output = capsys.readouterr().out

    assert "Please type a number from 1 to 5" in output
    assert "Bye!" in output
