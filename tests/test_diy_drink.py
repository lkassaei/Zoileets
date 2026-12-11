import pytest
from models import User, Ingredient, Drink, OfficialNutrition
from app import ask_number, choose_option, make_diy_drink, print_nutrition


# Helpers and fixtures
def fake_input(monkeypatch, answers):
    # Each call to input() returns the next answer in the list
    answers = iter(answers)
    monkeypatch.setattr("builtins.input", lambda prompt="": next(answers))

@pytest.fixture
def user(session):
    user = User(username="zoe", password="pw")
    session.add(user)
    session.commit()
    return user

@pytest.fixture
def ingredients(session):
    # Simple numbers so math is easy to check
    session.add_all([
        Ingredient(name="Espresso Forte shot", category="espresso", unit="shot", calories=10),
        Ingredient(name="2% milk", category="milk", unit="oz", calories=15, sodium=8),
        Ingredient(name="Monin syrup", category="syrup", unit="pump", calories=30, sugar=7),
    ])
    session.commit()


# ask_number
def test_ask_number_valid(monkeypatch):
    fake_input(monkeypatch, ["3"])
    assert ask_number("> ", 0, 6) == 3

def test_ask_number_retries_bad_input(monkeypatch):
    fake_input(monkeypatch, ["two", "", "9", "3"])
    assert ask_number("> ", 0, 6) == 3

def test_ask_number_accepts_edges(monkeypatch):
    fake_input(monkeypatch, ["0"])
    assert ask_number("> ", 0, 6) == 0

    fake_input(monkeypatch, ["6"])
    assert ask_number("> ", 0, 6) == 6


# choose_option
def test_choose_option_returns_option(monkeypatch):
    fake_input(monkeypatch, ["2"])
    assert choose_option("Hot or iced?", ["hot", "iced"]) == "iced"

def test_choose_option_none(monkeypatch):
    fake_input(monkeypatch, ["3"])
    assert choose_option("Hot or iced?", ["hot", "iced"]) is None

def test_choose_option_no_none_rejects_extra_number(monkeypatch):
    fake_input(monkeypatch, ["3", "1"])
    assert choose_option("Hot or iced?", ["hot", "iced"], allow_none=False) == "hot"

def test_choose_option_prints_numbered_list(monkeypatch, capsys):
    fake_input(monkeypatch, ["1"])
    choose_option("What milk?", ["2%", "oat"])
    out = capsys.readouterr().out

    # Question first, then each option numbered from 1, then "none" last
    assert out.splitlines() == [
        "What milk?",
        "    1. 2%",
        "    2. oat",
        "    3. none",
    ]

def test_choose_option_no_none_hides_none(monkeypatch, capsys):
    fake_input(monkeypatch, ["1"])
    choose_option("Hot or iced?", ["hot", "iced"], allow_none=False)
    out = capsys.readouterr().out

    assert "none" not in out

# make_diy_drink
def test_make_diy_drink(session, user, ingredients, monkeypatch, capsys):
    fake_input(monkeypatch, [
        "1",         # hot
        "2",         # M
        "2",         # 2 espresso shots
        "1",         # 2% milk
        "1", "2",    # Monin syrup, 2 pumps
        "3",         # no puree
        "4",         # no sauce
        "5",         # no topping
        "2",         # no protein
        "My Latte",  # name
    ])
    drink = make_diy_drink(session, user)

    assert drink.name == "zoe's My Latte"
    assert drink.temperature == "hot"
    assert drink.size == "M"
    assert drink.milk == "2%"
    assert drink.is_custom
    assert drink.created_by == user.id
    assert drink.computed_nutrition()["calories"] == 2 * 10 + 12 * 15 + 2 * 30  # 260
    assert "Saved zoe's My Latte!" in capsys.readouterr().out

def test_all_none_saves_nothing(session, user, ingredients, monkeypatch, capsys):
    fake_input(monkeypatch, [
        "1",  # hot
        "2",  # M
        "0",  # no espresso
        "7",  # no milk
        "4",  # no syrup
        "3",  # no puree
        "4",  # no sauce
        "5",  # no topping
        "2",  # no protein
    ])
    assert make_diy_drink(session, user) is None
    assert session.query(Drink).count() == 0
    assert "at least one ingredient" in capsys.readouterr().out

def test_milk_amount_depends_on_size_and_temp(session, user, ingredients, monkeypatch):
    fake_input(monkeypatch, [
        "2",  # iced
        "3",  # L
        "0",  # no espresso
        "1",  # 2% milk
        "4",  # no syrup
        "3",  # no puree
        "4",  # no sauce
        "5",  # no topping
        "2",  # no protein
        "",   # default name
    ])
    drink = make_diy_drink(session, user)

    milk_line = drink.ingredients[0]
    assert milk_line.ingredient.name == "2% milk"
    assert milk_line.quantity == 10.5

def test_blank_name_is_not_saved(session, user, ingredients, monkeypatch, capsys):
    fake_input(monkeypatch, [
        "1",  # hot
        "1",  # S
        "1",  # 1 espresso shot
        "7",  # no milk
        "4",  # no syrup
        "3",  # no puree
        "4",  # no sauce
        "5",  # no topping
        "2",  # no protein
        "",   # blank name
    ])
    drink = make_diy_drink(session, user)
    out = capsys.readouterr().out

    # Still shows nutrition under a placeholder name...
    assert drink.name == "zoe's drink"
    assert "=== zoe's drink (hot, S) ===" in out
    # ...but nothing is saved, so it can't show up on the menu
    assert "wasn't saved" in out
    assert session.query(Drink).count() == 0

# Answers for a 1-shot drink, up to (not including) the name
ONE_SHOT = ["1", "1", "1", "7", "4", "3", "4", "5", "2"]

def test_name_gets_username_prefix(session, user, ingredients, monkeypatch):
    fake_input(monkeypatch, ONE_SHOT + ["latte"])
    drink = make_diy_drink(session, user)

    assert drink.name == "zoe's latte"
    assert session.query(Drink).filter_by(name="zoe's latte").count() == 1

def test_typed_prefix_is_not_doubled(session, user, ingredients, monkeypatch):
    fake_input(monkeypatch, ONE_SHOT + ["Zoe's latte"])
    drink = make_diy_drink(session, user)

    assert drink.name == "zoe's latte"

def test_duplicate_name_asks_again(session, user, ingredients, monkeypatch, capsys):
    fake_input(monkeypatch, ONE_SHOT + ["latte"])
    make_diy_drink(session, user)

    # Same name again (different case) is rejected, then a new name works
    fake_input(monkeypatch, ONE_SHOT + ["LATTE", "mocha"])
    drink = make_diy_drink(session, user)

    assert '"zoe\'s LATTE" already exists' in capsys.readouterr().out
    assert drink.name == "zoe's mocha"
    assert session.query(Drink).count() == 2

def test_duplicate_name_then_blank_saves_nothing(session, user, ingredients, monkeypatch):
    fake_input(monkeypatch, ONE_SHOT + ["latte"])
    make_diy_drink(session, user)

    fake_input(monkeypatch, ONE_SHOT + ["latte", ""])
    make_diy_drink(session, user)

    assert session.query(Drink).count() == 1

def test_different_users_can_use_same_name(session, user, ingredients, monkeypatch):
    lily = User(username="lily", password="pw")
    session.add(lily)
    session.commit()

    fake_input(monkeypatch, ONE_SHOT + ["latte"])
    make_diy_drink(session, user)
    fake_input(monkeypatch, ONE_SHOT + ["latte"])
    make_diy_drink(session, lily)

    names = {d.name for d in session.query(Drink)}
    assert names == {"zoe's latte", "lily's latte"}

def test_prefix_alone_asks_again(session, user, ingredients, monkeypatch, capsys):
    fake_input(monkeypatch, ONE_SHOT + ["zoe's", "latte"])
    drink = make_diy_drink(session, user)

    assert "Please type a name after your username." in capsys.readouterr().out
    assert drink.name == "zoe's latte"


# print_nutrition
def test_print_nutrition_diy(session, user, ingredients, monkeypatch, capsys):
    fake_input(monkeypatch, ["1", "2", "2", "1", "1", "2", "3", "4", "5", "2", "My Latte"])
    drink = make_diy_drink(session, user)
    capsys.readouterr()  # clear the output from making the drink

    print_nutrition(session, drink)
    out = capsys.readouterr().out

    assert "=== zoe's My Latte (hot, M) ===" in out
    assert "Estimated from ingredients" in out
    assert "12 oz 2% milk" in out
    assert "260" in out   # calories
    assert "mg" in out    # sodium/cholesterol units

def test_print_nutrition_blank_value(session, capsys):
    drink = Drink(name="Test Latte", temperature="hot", size="M", is_custom=False)
    drink.official = OfficialNutrition(calories=100, dietary_fiber=None)
    session.add(drink)
    session.commit()

    print_nutrition(session, drink)
    out = capsys.readouterr().out

    assert "Peet's official nutrition" in out
    assert "100" in out
    assert "—" in out

def test_print_nutrition_menu_drink_has_no_ingredients(session, capsys):
    drink = Drink(name="Test Latte", temperature="hot", size="M", is_custom=False)
    drink.official = OfficialNutrition(calories=100)
    session.add(drink)
    session.commit()

    print_nutrition(session, drink)
    out = capsys.readouterr().out

    assert "Ingredients:" not in out
