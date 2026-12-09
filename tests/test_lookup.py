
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


def test_find_drink_excludes_diy(session):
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

    assert result is None


# -------------------------
# order_drink tests
# -------------------------

def test_order_drink_shows_available_sizes(session, monkeypatch, capsys):
    user = User(username="lily", password="1234")
    session.add(user)

    # Add different sizes and milk variations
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

    # Choose medium
    monkeypatch.setattr("builtins.input", lambda _: "M")

    drink = find_drink_name(session, "Latte")
    order_drink(session, user, drink)

    output = capsys.readouterr().out

    assert "S" in output
    assert "M" in output
    assert "L" in output
    assert output.count("M") == 2  # One in the list, one in confirmation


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

    # First enter an invalid size, then a valid size
    answers = iter(["XXL", "M"])
    monkeypatch.setattr("builtins.input", lambda _: next(answers))

    order_drink(session, user, drink)

    output = capsys.readouterr().out

    assert "Please choose one of the available sizes." in output
    assert "Ordering Latte in a M!" in output
