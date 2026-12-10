from models import User, Drink
from app import find_drink_name, order_drink


# -------------------------
# find_drink_name tests
# -------------------------

def test_find_existing_drink(session):
    drink = Drink(
        name="Latte",
        temperature="hot",
        size="M",
        milk="2%",
        is_custom=False
    )
    session.add(drink)
    session.commit()

    result = find_drink_name(session, "Latte")

    assert result is not None
    assert result.name == "Latte"


def test_find_nonexistent_drink(session):
    result = find_drink_name(session, "Hojicha")

    assert result is None


def test_find_existing_diy_drink(session):
    user = User(username="lily", password="1234")
    session.add(user)
    session.commit()

    drink = Drink(
        name="My Latte",
        temperature="hot",
        size="M",
        milk="2%",
        is_custom=True,
        created_by=user.id
    )
    session.add(drink)
    session.commit()

    result = find_drink_name(session, "My Latte")

    assert result is not None
    assert result.name == "My Latte"
    assert result.is_custom is True


# -------------------------
# order_drink tests
# -------------------------

def test_order_drink_shows_available_sizes(session, monkeypatch, capsys):
    user = User(username="lily", password="1234")
    session.add(user)

    drinks = [
        Drink(name="Latte", temperature="hot", size="S",
              milk="2%", is_custom=False),
        Drink(name="Latte", temperature="hot", size="M",
              milk="2%", is_custom=False),
        Drink(name="Latte", temperature="hot", size="L",
              milk="2%", is_custom=False),
        Drink(name="Latte", temperature="hot", size="M",
              milk="oat", is_custom=False),
    ]

    session.add_all(drinks)
    session.commit()

    # Choose option 2 (M).
    monkeypatch.setattr("builtins.input", lambda _: "2")

    drink = find_drink_name(session, "Latte")
    order_drink(session, user, drink)

    output = capsys.readouterr().out

    assert "Choose a size:" in output
    assert "1. L" in output
    assert "2. M" in output
    assert "3. S" in output
    assert "Ordering Latte in a M!" in output


def test_order_drink_rejects_invalid_size(session, monkeypatch, capsys):
    user = User(username="lily", password="1234")
    drink = Drink(
        name="Latte",
        temperature="hot",
        size="M",
        milk="2%",
        is_custom=False
    )

    session.add_all([user, drink])
    session.commit()

    # There is only one size, so option 1 selects M.
    # First enter an invalid option, then the valid one.
    answers = iter(["99", "1"])
    monkeypatch.setattr("builtins.input", lambda _: next(answers))

    order_drink(session, user, drink)

    output = capsys.readouterr().out

    assert "Ordering Latte in a M!" in output


def test_other_user_can_order_diy_drink(session, monkeypatch, capsys):
    creator = User(username="lily", password="1234")
    customer = User(username="zoe", password="5678")

    session.add_all([creator, customer])
    session.commit()

    diy_drink = Drink(
        name="Strawberry Matcha",
        temperature="iced",
        size="M",
        milk="oat",
        is_custom=True,
        created_by=creator.id
    )

    session.add(diy_drink)
    session.commit()

    result = find_drink_name(session, "Strawberry Matcha")

    assert result is not None
    assert result.name == "Strawberry Matcha"

    # Only one size is available, so choose option 1.
    monkeypatch.setattr("builtins.input", lambda _: "1")

    order_drink(session, customer, result)

    output = capsys.readouterr().out

    assert "Ordering Strawberry Matcha in a M!" in output