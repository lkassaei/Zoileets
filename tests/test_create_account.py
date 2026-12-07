
from models import User
from app import verify_username, create_account


def test_verify_new_username(session):
    assert verify_username(session, "lily") is True


def test_verify_existing_username(session):
    session.add(User(username="lily", password="1234"))
    session.commit()

    assert verify_username(session, "lily") is False


def test_create_account(session):
    create_account(session, "lily", "1234")

    user = session.query(User).filter_by(username="lily").first()

    assert user is not None
    assert user.username == "lily"
    assert user.password == "1234"


def test_create_multiple_accounts(session):
    create_account(session, "lily", "1234")
    create_account(session, "zoe", "5678")

    assert session.query(User).count() == 2
