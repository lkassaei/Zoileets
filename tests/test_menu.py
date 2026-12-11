from models import User, Drink
from app import show_menu


# Helpers
def add_user(session, username):
    user = User(username=username, password="pw")
    session.add(user)
    session.commit()
    return user

def add_drink(session, name, user=None):
    # No user = Peet's menu drink; a user = their DIY drink
    drink = Drink(
        name=name,
        temperature="hot",
        size="M",
        is_custom=user is not None,
        created_by=user.id if user else None,
    )
    session.add(drink)
    session.commit()


def test_menu_layout(session, capsys):
    # Both sections have a heading and indented drinks
    zoe = add_user(session, "zoe")
    add_drink(session, "Caramel Latte")
    add_drink(session, "Americano")
    add_drink(session, "zoe's Minty Mocha", zoe)

    show_menu(session)

    # Community drinks show just their name
    assert capsys.readouterr().out.splitlines() == [
        "",
        "Peet's drinks:",
        "    Americano",
        "    Caramel Latte",
        "",
        "Community drinks:",
        "    zoe's Minty Mocha",
        "",
    ]

def test_menu_lists_each_peets_drink_once(session, capsys):
    # Peet's has a row per size/milk, but the menu shows each name once
    add_drink(session, "Caramel Latte")
    add_drink(session, "Caramel Latte")

    show_menu(session)

    assert capsys.readouterr().out.count("Caramel Latte") == 1

def test_menu_same_name_different_users(session, capsys):
    # Both users named their drink "latte"; the username prefix tells them apart
    zoe = add_user(session, "zoe")
    lily = add_user(session, "lily")
    add_drink(session, "zoe's latte", zoe)
    add_drink(session, "lily's latte", lily)

    show_menu(session)
    out = capsys.readouterr().out

    assert "    lily's latte" in out
    assert "    zoe's latte" in out
    assert "(by" not in out

def test_menu_community_drinks_sorted(session, capsys):
    zoe = add_user(session, "zoe")
    lily = add_user(session, "lily")
    add_drink(session, "zoe's latte", zoe)
    add_drink(session, "lily's mocha", lily)

    show_menu(session)
    out = capsys.readouterr().out

    assert out.index("lily's mocha") < out.index("zoe's latte")

def test_menu_lists_each_community_drink_once(session, capsys):
    # One drink can have several rows (e.g. sizes), but the menu shows it once
    zoe = add_user(session, "zoe")
    add_drink(session, "zoe's latte", zoe)
    add_drink(session, "zoe's latte", zoe)

    show_menu(session)

    assert capsys.readouterr().out.count("zoe's latte") == 1

def test_menu_no_community_drinks_yet(session, capsys):
    add_drink(session, "Caramel Latte")

    show_menu(session)

    assert "    None yet. Type DIY to make the first one!" in capsys.readouterr().out
