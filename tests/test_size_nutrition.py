import pytest

from models import User, Drink, Ingredient, IngredientList, OfficialNutrition
from app import order_drink, find_drink_size


# -------------------------
# Helpers and fixtures
# -------------------------

def make_drink(name, temperature, size, milk, calories,
               is_default_milk=False, sugar=None):
    """A menu drink row with an official label."""
    drink = Drink(
        name=name,
        temperature=temperature,
        size=size,
        milk=milk,
        is_default_milk=is_default_milk,
        is_custom=False
    )
    drink.official = OfficialNutrition(calories=calories, sugar=sugar)
    return drink


@pytest.fixture
def user(session):
    user = User(username="zoe", password="1234")
    session.add(user)
    session.commit()
    return user


@pytest.fixture
def iced_lattes(session):
    """Iced Latte in S/M/L with 2% (default) and oat."""
    drinks = {
        ("S", "2%"): make_drink("Iced Latte", "iced", "S", "2%", 90, True, 7),
        ("M", "2%"): make_drink("Iced Latte", "iced", "M", "2%", 130, True, 10),
        ("L", "2%"): make_drink("Iced Latte", "iced", "L", "2%", 190, True, 15),
        ("S", "oat"): make_drink("Iced Latte", "iced", "S", "oat", 110),
        ("M", "oat"): make_drink("Iced Latte", "iced", "M", "oat", 150),
        ("L", "oat"): make_drink("Iced Latte", "iced", "L", "oat", 230),
    }
    session.add_all(drinks.values())
    session.commit()
    return drinks


def order(session, user, drink, monkeypatch, capsys, *answers):
    """Convert requested sizes into numbered UI choices before ordering."""
    size_options = (
        session.query(Drink.size)
        .filter_by(name=drink.name)
        .distinct()
        .order_by(Drink.size)
        .all()
    )
    sizes = [size[0] for size in size_options]

    numbered_answers = []

    for answer in answers:
        if answer in sizes:
            numbered_answers.append(str(sizes.index(answer) + 1))
        elif answer == "XL":
            numbered_answers.append("99")
        else:
            numbered_answers.append(answer)

    replies = iter(numbered_answers)
    monkeypatch.setattr("builtins.input", lambda _: next(replies))

    order_drink(session, user, drink)

    return capsys.readouterr().out


# -------------------------
# order_drink prints the chosen size's nutrition
# -------------------------

@pytest.mark.parametrize("size, calories, sugar", [
    ("S", 90, 7),
    ("M", 130, 10),
    ("L", 190, 15),
])
def test_order_prints_nutrition_for_each_size(
    session, user, iced_lattes, monkeypatch, capsys,
    size, calories, sugar
):
    output = order(
        session, user, iced_lattes[("S", "2%")],
        monkeypatch, capsys, size
    )

    assert f"=== Iced Latte (iced, {size}) ===" in output
    assert f"Calories        {calories:>7}" in output
    assert f"  Sugar         {sugar:>7.1f} g" in output
    assert f"Ordering Iced Latte in a {size}!" in output


def test_sizes_print_different_nutrition(
    session, user, iced_lattes, monkeypatch, capsys
):
    start = iced_lattes[("M", "2%")]

    small = order(session, user, start, monkeypatch, capsys, "S")
    large = order(session, user, start, monkeypatch, capsys, "L")

    assert small != large
    assert "90" in small and "190" not in small
    assert "190" in large


def test_order_keeps_chosen_milk(
    session, user, iced_lattes, monkeypatch, capsys
):
    # Oat small -> oat large (230 cal), not 2% large (190 cal).
    output = order(
        session, user, iced_lattes[("S", "oat")],
        monkeypatch, capsys, "L"
    )

    assert f"Calories        {230:>7}" in output
    assert f"Calories        {190:>7}" not in output


def test_invalid_size_then_valid_prints_only_valid_label(
    session, user, iced_lattes, monkeypatch, capsys
):
    output = order(
        session, user, iced_lattes[("S", "2%")],
        monkeypatch, capsys, "XL", "M"
    )

    assert output.count("=== Iced Latte") == 1
    assert "(iced, M)" in output


def test_order_drink_with_one_size(
    session, user, monkeypatch, capsys
):
    drink = make_drink("Drip Coffee", "hot", "One size", None, 5, True)
    session.add(drink)
    session.commit()

    output = order(
        session, user, drink, monkeypatch, capsys, "One size"
    )

    assert "=== Drip Coffee (hot, One size) ===" in output
    assert "Peet's official nutrition" in output


def test_order_diy_drink_shows_estimated_label(
    session, user, monkeypatch, capsys
):
    milk = Ingredient(
        name="2% milk",
        category="milk",
        unit="oz",
        calories=15,
        cals_from_fat=5,
        total_fat=0.6,
        saturated_fat=0.4,
        trans_fat=0,
        cholesterol=2.5,
        sodium=12,
        carbohydrates=1.5,
        dietary_fiber=0,
        sugar=1.5,
        protein=1
    )

    diy = Drink(
        name="Zoe's Latte",
        temperature="iced",
        size="M",
        milk="2%",
        is_custom=True,
        created_by=user.id
    )
    diy.ingredients.append(
        IngredientList(ingredient=milk, quantity=7, unit="oz")
    )

    session.add(diy)
    session.commit()

    output = order(
        session, user, diy, monkeypatch, capsys, "M"
    )

    assert "=== Zoe's Latte (iced, M) ===" in output
    assert "Estimated from ingredients" in output
    assert "7 oz 2% milk" in output
    assert f"Calories        {105:>7}" in output


# -------------------------
# find_drink_size
# -------------------------

def test_find_size_matches_size_temp_and_milk(session, iced_lattes):
    result = find_drink_size(session, iced_lattes[("S", "oat")], "M")

    assert result is iced_lattes[("M", "oat")]


def test_find_size_returns_same_row_for_same_size(session, iced_lattes):
    start = iced_lattes[("L", "2%")]

    assert find_drink_size(session, start, "L") is start


def test_find_size_falls_back_to_default_milk(session):
    small_almond = make_drink("Mocha", "hot", "S", "almond", 200)
    large_2pct = make_drink("Mocha", "hot", "L", "2%", 400, True)
    large_whole = make_drink("Mocha", "hot", "L", "whole", 450)

    session.add_all([small_almond, large_2pct, large_whole])
    session.commit()

    assert find_drink_size(session, small_almond, "L") is large_2pct


def test_find_size_prefers_same_temperature(session):
    hot_s = make_drink("Chai", "hot", "S", "2%", 150, True)
    hot_l = make_drink("Chai", "hot", "L", "2%", 300, True)
    iced_l = make_drink("Chai", "iced", "L", "2%", 250, True)

    session.add_all([hot_s, iced_l, hot_l])
    session.commit()

    assert find_drink_size(session, hot_s, "L") is hot_l


def test_find_size_uses_any_row_when_no_default(session):
    small = make_drink("Cold Brew", "iced", "S", None, 5)
    large = make_drink("Cold Brew", "iced", "L", None, 10)

    session.add_all([small, large])
    session.commit()

    assert find_drink_size(session, small, "L") is large


def test_find_size_returns_original_when_size_missing(session, iced_lattes):
    start = iced_lattes[("M", "2%")]

    assert find_drink_size(session, start, "XL") is start


def test_find_size_ignores_other_drinks(session, iced_lattes):
    other = make_drink("Iced Mocha", "iced", "L", "2%", 400, True)
    session.add(other)
    session.commit()

    result = find_drink_size(session, iced_lattes[("S", "2%")], "L")

    assert result.name == "Iced Latte"
    assert result is iced_lattes[("L", "2%")]