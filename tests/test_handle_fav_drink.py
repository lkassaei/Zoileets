
from models import User, Drink, Favorite
from app import add_favorite, edit_favorite, show_fav_drinks


# Helper functions to create test users and drinks

def create_test_user(session, username):
    user = User(username=username, password="password")
    session.add(user)
    session.commit()
    return user


def create_test_drink(session, name, is_custom=False, user=None):
    drink = Drink(
        name=name,
        temperature="hot",
        size="M",
        is_custom=is_custom,
        created_by=user.id if user and is_custom else None
    )
    session.add(drink)
    session.commit()
    return drink


# ADD FAVORITE TESTS

def test_add_regular_drink_to_favorites(session, monkeypatch):
    user = create_test_user(session, "lily")
    drink = create_test_drink(session, "Latte")

    monkeypatch.setattr("builtins.input", lambda _: "Latte")

    add_favorite(session, user)

    favorite = session.query(Favorite).filter_by(
        user_id=user.id,
        drink_id=drink.id
    ).first()

    assert favorite is not None


def test_add_diy_drink_to_favorites(session, monkeypatch):
    user = create_test_user(session, "lily")
    drink = create_test_drink(session, "Lily's Special", True, user)

    monkeypatch.setattr("builtins.input", lambda _: "Lily's Special")

    add_favorite(session, user)

    favorite = session.query(Favorite).filter_by(
        user_id=user.id,
        drink_id=drink.id
    ).first()

    assert favorite is not None


def test_cannot_add_same_favorite_twice(session, monkeypatch):
    user = create_test_user(session, "lily")
    drink = create_test_drink(session, "Latte")

    session.add(Favorite(user_id=user.id, drink_id=drink.id))
    session.commit()

    monkeypatch.setattr("builtins.input", lambda _: "Latte")

    add_favorite(session, user)

    favorites = session.query(Favorite).filter_by(
        user_id=user.id,
        drink_id=drink.id
    ).all()

    assert len(favorites) == 1


def test_add_nonexistent_drink(session, monkeypatch, capsys):
    user = create_test_user(session, "lily")

    monkeypatch.setattr("builtins.input", lambda _: "Fake Drink")

    add_favorite(session, user)

    assert session.query(Favorite).count() == 0
    assert "Drink not found" in capsys.readouterr().out


# VIEW FAVORITES TESTS

def test_view_favorites(session, monkeypatch, capsys):
    user = create_test_user(session, "lily")
    drink = create_test_drink(session, "Latte")

    session.add(Favorite(user_id=user.id, drink_id=drink.id))
    session.commit()

    # Choose option 4 to go back
    monkeypatch.setattr("builtins.input", lambda _: "4")

    show_fav_drinks(session, user)

    assert "Latte" in capsys.readouterr().out


def test_user_cannot_see_other_users_favorites(session, monkeypatch, capsys):
    lily = create_test_user(session, "lily")
    zoe = create_test_user(session, "zoe")

    drink = create_test_drink(session, "Latte")

    session.add(Favorite(user_id=zoe.id, drink_id=drink.id))
    session.commit()

    monkeypatch.setattr("builtins.input", lambda _: "4")

    show_fav_drinks(session, lily)

    output = capsys.readouterr().out

    assert "Latte" not in output
    assert "don't have any favorites" in output


def test_order_without_favorites(session, monkeypatch, capsys):
    user = create_test_user(session, "lily")

    # Choose option 2, then option 4 to go back
    answers = iter(["2", "4"])
    monkeypatch.setattr("builtins.input", lambda _: next(answers))

    show_fav_drinks(session, user)

    output = capsys.readouterr().out

    assert "don't have any favorite drinks to order" in output


def test_edit_without_favorites(session, monkeypatch, capsys):
    user = create_test_user(session, "lily")

    # Choose option 3, then option 4 to go back
    answers = iter(["3", "4"])
    monkeypatch.setattr("builtins.input", lambda _: next(answers))

    show_fav_drinks(session, user)

    output = capsys.readouterr().out

    assert "don't have any favorite drinks to edit" in output


# EDIT FAVORITE TESTS

def test_edit_favorite(session, monkeypatch):
    user = create_test_user(session, "lily")
    old_drink = create_test_drink(session, "Latte")
    new_drink = create_test_drink(session, "Americano")

    favorite = Favorite(user_id=user.id, drink_id=old_drink.id)
    session.add(favorite)
    session.commit()

    # First input selects favorite 1, second enters new drink name
    answers = iter(["1", "Americano"])
    monkeypatch.setattr("builtins.input", lambda _: next(answers))

    edit_favorite(session, user, [favorite])

    assert favorite.drink_id == new_drink.id


def test_edit_favorite_to_existing_favorite(session, monkeypatch, capsys):
    user = create_test_user(session, "lily")
    latte = create_test_drink(session, "Latte")
    americano = create_test_drink(session, "Americano")

    session.add_all([
        Favorite(user_id=user.id, drink_id=latte.id),
        Favorite(user_id=user.id, drink_id=americano.id)
    ])
    session.commit()

    favorites = (
        session.query(Favorite)
        .filter_by(user_id=user.id)
        .order_by(Favorite.drink_id)
        .all()
    )

    answers = iter(["1", "Americano"])
    monkeypatch.setattr("builtins.input", lambda _: next(answers))

    edit_favorite(session, user, favorites)

    assert favorites[0].drink_id == latte.id
    assert "already in your favorites" in capsys.readouterr().out


def test_edit_favorite_to_nonexistent_drink(session, monkeypatch, capsys):
    user = create_test_user(session, "lily")
    latte = create_test_drink(session, "Latte")

    favorite = Favorite(user_id=user.id, drink_id=latte.id)
    session.add(favorite)
    session.commit()

    answers = iter(["1", "Fake Drink"])
    monkeypatch.setattr("builtins.input", lambda _: next(answers))

    edit_favorite(session, user, [favorite])

    assert favorite.drink_id == latte.id
    assert "Drink not found" in capsys.readouterr().out


# ORDER FAVORITE TEST

def test_order_favorite(session, monkeypatch):
    user = create_test_user(session, "lily")
    drink = create_test_drink(session, "Latte")

    session.add(Favorite(user_id=user.id, drink_id=drink.id))
    session.commit()

    ordered_drinks = []

    def fake_order_drink(session, user, drink):
        ordered_drinks.append(drink)

    monkeypatch.setattr("app.order_drink", fake_order_drink)

    # Option 2 = order, 1 = first favorite, 4 = back
    answers = iter(["2", "1", "4"])
    monkeypatch.setattr("builtins.input", lambda _: next(answers))

    show_fav_drinks(session, user)

    assert len(ordered_drinks) == 1
    assert ordered_drinks[0].id == drink.id


# ADD FAVORITE THROUGH MENU

def test_add_favorite_through_menu(session, monkeypatch):
    user = create_test_user(session, "lily")
    drink = create_test_drink(session, "Latte")

    # Option 1 = add, then enter drink name, then option 4 = back
    answers = iter(["1", "Latte", "4"])
    monkeypatch.setattr("builtins.input", lambda _: next(answers))

    show_fav_drinks(session, user)

    favorite = session.query(Favorite).filter_by(
        user_id=user.id,
        drink_id=drink.id
    ).first()

    assert favorite is not None


# EDIT FAVORITE THROUGH MENU

def test_edit_favorite_through_menu(session, monkeypatch):
    user = create_test_user(session, "lily")
    latte = create_test_drink(session, "Latte")
    americano = create_test_drink(session, "Americano")

    session.add(Favorite(user_id=user.id, drink_id=latte.id))
    session.commit()

    # Option 3 = edit, 1 = first favorite, enter new name, 4 = back
    answers = iter(["3", "1", "Americano", "4"])
    monkeypatch.setattr("builtins.input", lambda _: next(answers))

    show_fav_drinks(session, user)

    favorite = session.query(Favorite).filter_by(
        user_id=user.id
    ).first()

    assert favorite.drink_id == americano.id
