from database import SessionLocal
from models import User, Drink, Ingredient, IngredientList, Favorite
from sqlalchemy import func

# Nutrient key -> label to print, unit in print order
NUTRITION_LABELS = {
    "calories": ("Calories", ""),
    "cals_from_fat": ("  from fat", ""),
    "total_fat": ("Total fat", "g"),
    "saturated_fat": ("  Saturated fat", "g"),
    "trans_fat": ("  Trans fat", "g"),
    "cholesterol": ("Cholesterol", "mg"),
    "sodium": ("Sodium", "mg"),
    "carbohydrates": ("Carbohydrates", "g"),
    "dietary_fiber": ("  Dietary fiber", "g"),
    "sugar": ("  Sugar", "g"),
    "protein": ("Protein", "g"),
}

# How much milk Peet's uses in a latte by (size and temp)
MILK_OZ = {
    ("S", "hot"): 10, ("M", "hot"): 12, ("L", "hot"): 14,
    ("S", "iced"): 5, ("M", "iced"): 7, ("L", "iced"): 10.5,
}

# What the user sees -> ingredient name in the database, value for Drink.milk
MILK_OPTIONS = {
    "2%": ("2% milk", "2%"),
    "nonfat": ("Nonfat milk", "nonfat"),
    "whole": ("Whole milk", "whole"),
    "almond": ("Califia almond milk", "almond"),
    "oat": ("Chobani barista oat milk", "oat"),
    "ripple": ("Ripple barista milk", "ripple"),
}

# What the user sees -> ingredient name in the database
SYRUP_OPTIONS = {
    "vanilla (or any Monin flavor)": "Monin syrup",
    "sugar-free vanilla": "Monin sugar-free syrup",
    "simple syrup": "Peet's simple syrup",
}
PUREE_OPTIONS = {
    "fruit puree": "Fruit puree",
    "passion fruit puree": "Passion fruit puree",
}
SAUCE_OPTIONS = {
    "caramel": "Caramel sauce",
    "chocolate": "Chocolate sauce",
    "white chocolate": "White chocolate sauce",
}
TOPPING_OPTIONS = {
    "whipped cream": "Whipped cream",
    "peppermint crunchies": "Peppermint crunchies",
    "mint matcha dream top": "Mint matcha dream top",
    "vanilla dream top": "Vanilla dream top",
}

def main():
    user = start()
    if user is None:
        return
    main_menu(user)
    
def start():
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
                    user = create_account(session, username, password)
                    account_created = True
                    print("Account created successfully!\n")

                # Repeat
                else:
                    print("Username is not unique. Try again.\n")
    
    # The user must re-run the program if they enter bad input initially
    else:
        print("Type Y or N next time.\n")
        return None
    return user
    
def main_menu(user):
    while True:
        print("\n=== Peet's Menu ===")
        print("1. Order a drink")
        print("2. Make your own drink (DIY)")
        print("3. View Peet's menu")
        print("4. View favorite drinks")
        print("5. Quit")

        choice = ask_number("Choose an option (1-5): ", 1, 5)

        if choice == 5:
            print("Bye! (^_^)/")
            break

        with SessionLocal() as session:
            if choice == 1:
                name = input("Enter the drink name: ").strip()
                drink = find_drink_name(session, name)

                if drink is None:
                    print("Drink not found. Try again or view the menu!")
                else:
                    order_drink(session, user, drink)

            elif choice == 2:
                make_diy_drink(session, user)

            elif choice == 3:
                show_menu(session)

            elif choice == 4:
                show_fav_drinks(session, user)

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
    session.refresh(user) # reload id/username so they work after session closes
    return user

# Returns the User if username and password match, None otherwise
def login(session, username, password):
    # Look for user in database
    user = session.query(User).filter_by(username = username).first()

    # User DNE or incorrect password
    if (user is None or user.password != password):
        return None
    return user      

# Determines what the user wants from what they typed
def parse_choice(choice):
    command = choice.strip().lower()
    if not command:
        return "empty"
    if command in ("quit", "diy", "menu", "fav"):
        return command
    return "drink"

def show_menu(session):
    # Peet's drinks: each name once (there's a row per size/milk), A to Z
    names = session.query(Drink.name).filter_by(is_custom = False).distinct().order_by(Drink.name)
    print("\nPeet's drinks:")
    for (name,) in names: # unpacks tuples like ('Americano',)
        print(f"    {name}")

    # Community drinks: every user's saved DIY drinks, A to Z
    # Names already start with the creator's username (e.g. "zoe's latte")
    community = (
        session.query(Drink.name)
        .filter(Drink.is_custom == True)
        .distinct()
        .order_by(Drink.name)
    )
    print("\nCommunity drinks:")
    found_any = False # stays False if nobody has saved a DIY drink yet
    for (name,) in community:
        print(f"    {name}")
        found_any = True
    if not found_any:
        print("    None yet. Type DIY to make the first one!")
    print()

def ask_number(prompt, low, high):
    # Keep asking until user types a whole number from low to high
    while True:
        answer = input(prompt).strip()
        try:
            number = int(answer)
        except ValueError:
            print(f"Please type a number from {low} to {high}")
            continue
        if low <= number <= high:
            return number
        print(f"Please type a number from {low} to {high}")
    
def choose_option(question, options, allow_none=True):
    # Print a numbered list and return chosen option or None
    print(question)

    # Print each option with a number (none at the end)
    for number, option in enumerate(options, start=1):
        print(f"    {number}. {option}")
    if allow_none:
        print(f"    {len(options) + 1}. none")

    # The highest valid number depends on whether "none" was shown
    highest = len(options) + 1 if allow_none else len(options)

    # ask_number keeps asking until the user types a number from 1 to highest
    choice = ask_number("> ", 1, highest)

    # Return none or option based on choice
    if choice == len(options) + 1:
        return None
    return options[choice - 1]

# Make DIY drinks
def make_diy_drink(session, user):
    print("Yay! Let’s go through some options (^з^)-☆")

    # Basics
    temperature = choose_option("Hot or iced?", ["hot", "iced"], allow_none=False)
    size = choose_option("What size?", ["S", "M", "L"], allow_none=False)

    # Each ingredient category -> quantity
    choices = {}

    shots = ask_number("How many espresso shots? (0-6) ", 0, 6)
    if shots > 0:
        choices["Espresso Forte shot"] = shots

    milk = choose_option("What milk?", list(MILK_OPTIONS))
    milk_type = None
    if milk is not None:
        milk_name, milk_type = MILK_OPTIONS[milk]
        choices[milk_name] = MILK_OZ[(size, temperature)]

    # Pump-based ingredients: ask which one, then how many pumps
    for question, options in [
        ("What syrup?", SYRUP_OPTIONS),
        ("What fruit puree?", PUREE_OPTIONS),
        ("What sauce?", SAUCE_OPTIONS),
    ]:
        picked = choose_option(question, list(options))
        if picked is not None:
            pumps = ask_number("How many pumps? (1-8) ", 1, 8)
            name = options[picked]
            choices[name] = choices.get(name, 0) + pumps

    # Toppings and add-ins
    topping = choose_option("What topping?", list(TOPPING_OPTIONS))
    if topping is not None:
        choices[TOPPING_OPTIONS[topping]] = 1

    add_in = choose_option("Add protein?", ["whey protein powder"])
    if add_in is not None:
        choices["Whey protein powder"] = ask_number("How many scoops? (1-3) ", 1, 3)

    # Catch if the drink doesn't contain anything
    if not choices:
        print("A drink needs at least one ingredient. Let's try again later!\n")
        return None

    # Only named drinks get saved and shown on the menu
    # Saved names always start with the username, e.g. "zoe67's latte"
    full_name = ask_diy_name(session, user)
    drink_name = full_name or f"{user.username}'s drink"

    # Build the drink
    drink = Drink(
        name=drink_name,
        temperature=temperature,
        size=size,
        milk=milk_type, 
        is_custom=True,
        created_by=user.id,
    )
    session.add(drink)

    # Build its ingredient list
    for ingredient_name, quantity in choices.items():
        ingredient = session.query(Ingredient).filter_by(name=ingredient_name).first()
        if ingredient is None:
            print(f"Sorry, {ingredient_name} isn't in the database.")
            session.rollback()
            return None
        drink.ingredients.append(
            IngredientList(ingredient=ingredient, quantity=quantity, unit=ingredient.unit)
        )

    # Named custom drink is saved so everyone can see it on the menu
    if full_name:
        session.commit()
        print(f"\nSaved {drink.name}!")
        print_nutrition(session, drink)
        return drink

    # Typing a blank name will show the nutrition, then undo so nothing is saved
    print("\nNo name, so this drink wasn't saved or added to the menu.")
    print_nutrition(session, drink)
    session.rollback()
    return drink

# Ask for a DIY drink name and put the username in front of it
# Returns the full name ("username's latte"), or None if the user left it blank
def ask_diy_name(session, user):
    prefix = f"{user.username}'s "
    while True:
        typed_name = input("Name your drink (leave blank to skip saving): ").strip()
        if not typed_name:
            return None

        # Don't double the prefix if the user already typed "username's latte"
        if (typed_name + " ").lower().startswith(prefix.lower()):
            typed_name = typed_name[len(prefix):].strip()
            if not typed_name:
                print("Please type a name after your username.")
                continue
        full_name = prefix + typed_name

        # The name must not match any drink already in the database (ignoring case)
        if diy_name_taken(session, full_name):
            print(f'"{full_name}" already exists. Pick a different name.')
            continue
        return full_name

# Returns True if any drink already has this name (ignoring case)
def diy_name_taken(session, name):
    match = session.query(Drink).filter(func.lower(Drink.name) == name.lower()).first()
    return match is not None

# Print a nutrition label for any drink (menu or DIY)
def print_nutrition(session, drink):
    nutrition = drink.nutrition()

    # Header
    print(f"\n=== {drink.name} ({drink.temperature}, {drink.size}) ===")
    if nutrition["source"] == "official":
        print("Peet's official nutrition")
    else:
        print("Estimated from ingredients")

    # Ingredients, only for DIY drinks
    if drink.is_custom:
        print("\nIngredients:")
        for line in drink.ingredients:
            print(f"  {line.quantity:g} {line.unit} {line.ingredient.name}")

    # Nutrients
    print()
    for key, (label, unit) in NUTRITION_LABELS.items():
        value = nutrition[key]

        # Peet's labels sometimes leave a value blank
        if value is None:
            print(f"{label:<16}{'—':>7}")
        elif key in ("calories", "cals_from_fat"):
            print(f"{label:<16}{value:>7.0f}")
        else:
            print(f"{label:<16}{value:>7.1f} {unit}")
    print()


# Show a user's favorite drinks
def show_fav_drinks(session, user):
    while True:
        # Only get this user's favorites
        favorites = (
            session.query(Favorite)
            .filter_by(user_id=user.id)
            .order_by(Favorite.drink_id)
            .all()
        )

        print("\nYour favorite drinks:")

        # Handle case if no favorites
        if not favorites:
            print("You don't have any favorites yet!")
        else:
            # Display favorite drink
            for number, favorite in enumerate(favorites, start=1):
                # This prevents the app from displaying a size or temperature the user never selected
                drink = favorite.drink
                print(f"    {number}. {drink.name}")

        print("\nWhat would you like to do?")
        print("1. Add a favorite")
        print("2. Order a favorite")
        print("3. Edit a favorite")
        print("4. Go back")

        choice = ask_number("Choose an option (1-4): ", 1, 4)

        if choice == 1:
            add_favorite(session, user)

        elif choice == 2:
            if favorites:
                number = ask_number(
                    "Which favorite would you like to order? ",
                    1,
                    len(favorites)
                )
                order_drink(session, user, favorites[number - 1].drink)
            else:
                print("You don't have any favorite drinks to order! Add one first.")

        elif choice == 3:
            if favorites:
                edit_favorite(session, user, favorites)
            else:
                print("You don't have any favorite drinks to edit! Add one first.")

        elif choice == 4:
            return

# User wants to add a favorite drink
def add_favorite(session, user):
    name = input("What drink would you like to favorite? ").strip()

    drink = find_drink_name(session, name)

    # Drink must exist
    if drink is None:
        print("Drink not found. Try again!")
        return

    # Check whether this user already favorited this drink
    existing = session.query(Favorite).filter_by(
        user_id=user.id,
        drink_id=drink.id
    ).first()

    if existing is not None:
        print("This drink is already in your favorites!")
        return

    # Create new favorite
    favorite = Favorite(user_id=user.id, drink_id=drink.id)
    session.add(favorite)
    session.commit()

    print(f"{drink.name} was added to your favorites!")

# User wants to edit their favorite drink
def edit_favorite(session, user, favorites):
    number = ask_number(
        "Which favorite would you like to edit? ",
        1,
        len(favorites)
    )

    favorite = favorites[number - 1]

    new_name = input("What drink would you like instead? ").strip()
    new_drink = find_drink_name(session, new_name)

    # New drink must exist
    if new_drink is None:
        print("Drink not found. Your favorite was not changed.")
        return

    # Don't allow duplicate favorites
    existing = session.query(Favorite).filter_by(
        user_id=user.id,
        drink_id=new_drink.id
    ).first()

    if existing is not None:
        print("That drink is already in your favorites!")
        return

    favorite.drink_id = new_drink.id
    session.commit()

    print(f"Favorite updated to {new_drink.name}!")

# Order a drink
def order_drink(session, user, drink):
    # Get all available sizes
    size_options = (
        session.query(Drink.size)
        .filter_by(name=drink.name)
        .distinct()
        .order_by(Drink.size)
        .all()
    )

    sizes = [size[0] for size in size_options]

    # Let the user choose a size by number
    size = choose_option("Choose a size:", sizes, allow_none=False)

    # Find the matching drink row
    drink = find_drink_size(session, drink, size)

    print_nutrition(session, drink)
    print(f"Ordering {drink.name} in a {size}! Thank you for coming to Peet's, {user.username}!")

# Find a drink in menu by name, user should be able to find any type
def find_drink_name(session, typed):
    # Ensure no case sensitivity
    return (
        session.query(Drink)
        .filter(func.lower(Drink.name) == typed.strip().lower())
        .first()
    )

# Find the version of a drink in the given size
# Prefers the same temp and milk, then the default milk, then any row of that size
def find_drink_size(session, drink, size):
    same_size = session.query(Drink).filter_by(name=drink.name, size=size)
    return (
        same_size.filter_by(temperature=drink.temperature, milk=drink.milk).first()
        or same_size.filter_by(temperature=drink.temperature, is_default_milk=True).first()
        or same_size.filter_by(is_default_milk=True).first()
        or same_size.first()
        or drink
    )
                 
if __name__ == "__main__":
    main()
