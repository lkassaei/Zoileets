from database import SessionLocal
from models import User

def main():
    # Understand if the user should login/create account
    print("Welcome to Peet’s! (≧▽≦)\n")
    answer = input("Do you have an account? (Y/N): ").strip().upper()    

    # Login
    if (answer == 'Y'):
        print("Logging in!\n")
        username = input("Username: ").strip()
        # Catch empty username
        if not username:
            print("Username cannot be empty.\n")
            return
        
        # Open session for database queries
        with SessionLocal() as session:
            # verify_username returns True when username is NOT taken
            if verify_username(session, username):
                print("Username does not exist.\n")
                return

            # User has 3 password attempts
            attempts = 3
            user = None
            while (user is None and attempts > 0):
                password = input("Password: ")
                user = login(session, username, password)
                if (user is None):
                    attempts -= 1
                    print(f"Password is wrong. {attempts} attempt(s) left.\n")
            if user is None:
                print("Too many failed attempts.\n")
                return
            
            print(f"Welcome back, {user.username}!\n")   
                
    # Create account
    elif (answer == 'N'):
        account_created = False
        # Keep prompting until the user's username is unique 
        while (account_created == False):
            print("Create Account: \n")
            username = input("Username: ").strip()

            # Catch if they entered an empty username
            if not username:
                print("Username cannot be empty.\n")
                continue

            # Open a session to do database queries
            with SessionLocal() as session:
                # Make sure the username is unique
                verified = verify_username(session, username)

                # If the username is unique, have the user choose a password
                if (verified):
                    password = input("Password: ")

                    # Catch if they entered an empty password
                    if not password:
                        print("Password cannot be empty.\n")
                        continue

                    # Save username/password into database
                    create_account(session, username, password)
                    account_created = True
                    print("Account created successfully!\n")

                # Repeat
                else:
                    print("Username is not unique. Try again.\n")
    
    # Handle bad input. Unlinke with a non-unique username, 
    # The user must re-run the program if they enter bad input initially
    else:
        print("Type Y or N next time.\n")

# Returns true if the username is unique in the database, false otherwise
def verify_username(session, username):
    # Look for a match to the username in the database
    user = session.query(User).filter_by(username = username).first()

    # If we don't find a match, its unique
    if (user == None):
        return True

    # It is not unique
    return False

# Save the username and password into the database
def create_account(session, username, password):
    # Create new user 
    user = User(username = username, password = password)

    # Add the user to the session and commit changes
    session.add(user)
    session.commit()

# Returns the User if username and password match, None otherwise
def login(session, username, password):
    # Look for user in database
    user = session.query(User).filter_by(username = username).first()

    # User DNE or incorrect password
    if (user is None or user.password != password):
        return None
    return user      
                        
if __name__ == "__main__":
    main()
