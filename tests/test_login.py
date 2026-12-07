from app import create_account, login


def test_login_success(session):
    create_account(session, "zoe", "5678")
    user = login(session, "zoe", "5678")
    assert user is not None
    assert user.username == "zoe"


def test_login_wrong_password(session):
    create_account(session, "zoe", "5678")
    assert login(session, "zoe", "wrong") is None


def test_login_unknown_user(session):
    assert login(session, "nobody", "1234") is None