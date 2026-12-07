from database import SessionLocal
from models import User

def main():
    print("Welcome to Peet’s! (≧▽≦)\n")
    answer = input("Do you have an account? (Y/N): ").strip().upper()    
    if (answer == 'Y'):
        print("Login feature coming soon!\n")
    elif (answer == 'N'):
        account_created = False
        while (account_created == False):
            print("Create Account: \n")
            username = input("What do you want your username to be: ").strip()

            if not username:
                print("Username cannot be empty.\n")
                continue

            with SessionLocal() as session:
                verified = verify_username(session, username)
                if (verified):
                    password = input("What do you want your password to be: ")

                    if not password:
                        print("Password cannot be empty.\n")
                        continue

                    create_account(session, username, password)
                    account_created = True
                    print("Account created successfully!\n")

                else:
                    print("Username is not unique. Try again.\n")
    else:
        print("Type Y or N next time.\n")

def verify_username(session, username):
    user = session.query(User).filter_by(username = username).first()
    if (user == None):
        return True
    return False


def create_account(session, username, password):
    user = User(username = username, password = password)
    session.add(user)
    session.commit()
                              
if __name__ == "__main__":
    main()
