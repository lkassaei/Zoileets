
import json
from pathlib import Path
from database import Base, SessionLocal
from models import Ingredient, Drink, IngredientList, OfficialNutrition

# JSON nutrient names mapped to the column names in models.py
NUTRIENT_MAP = {
    "calories": "calories",
    "fat_calories": "cals_from_fat",
    "fat_g": "total_fat",
    "saturated_fat_g": "saturated_fat",
    "trans_fat_g": "trans_fat",
    "cholesterol_mg": "cholesterol",
    "sodium_mg": "sodium",
    "carbs_g": "carbohydrates",
    "fiber_g": "dietary_fiber",
    "sugar_g": "sugar",
    "protein_g": "protein",
}


# Recipe milk name -> database ingredient name
MILKS = {
    "2%": ("2% milk", "milk"),
    "nonfat": ("Nonfat milk", "milk"),
    "whole": ("Whole milk", "milk"),
    "almond": ("Califia almond milk", "almond"),
    "oat": ("Chobani barista oat milk", None),
    "ripple": ("Ripple barista milk", None),
}


# Recipe field -> (ingredient name, category, unit, allergens)
COUNTED_INGREDIENTS = {
    "espresso_shots": (
        "Espresso Forte shot", "espresso", "shot", None
    ),
    "monin_syrup_pumps": (
        "Monin syrup", "syrup", "pump", None
    ),
    "monin_sf_syrup_pumps": (
        "Monin sugar-free syrup", "syrup", "pump", None
    ),
    "caramel_sauce_pumps": (
        "Caramel sauce", "sauce", "pump", "milk"
    ),
    "chocolate_sauce_pumps": (
        "Chocolate sauce", "sauce", "pump", "milk"
    ),
    "white_chocolate_sauce_pumps": (
        "White chocolate sauce", "sauce", "pump", "milk"
    ),
    "simple_syrup_pumps": (
        "Peet's simple syrup", "syrup", "pump", None
    ),
    "puree_pumps": (
        "Fruit puree", "syrup", "pump", None
    ),
    "whipped_cream": (
        "Whipped cream", "topping", "serving", "milk"
    ),
    "whey_protein_scoops": (
        "Whey protein powder", "add-in", "scoop", "milk"
    ),
    "peppermint_crunchies": (
        "Peppermint crunchies", "topping", "serving", None
    ),
}


# Extra ingredients listed in Peet's modifier data
EXTRA_MODIFIERS = {
    "Monin Passion Fruit Puree - 1 pump": (
        "Passion fruit puree", "syrup", "pump"
    ),
    "Mint Matcha Dream Top - as modifier": (
        "Mint matcha dream top", "topping", "serving"
    ),
    "Vanilla Dream Top - as modifier": (
        "Vanilla dream top", "topping", "serving"
    ),
}


# One nutrition-file row is mislabeled "Flavored Mocha" (actually Hazelnut Mocha (hot, Large, almond)), so save it under the real name.
RECIPE_NAME_ALIASES = {
    "Flavored Mocha": "Hazelnut Mocha",
}


def get_data_directory():
    """Find the folder containing the two JSON files."""
    project_dir = Path(__file__).parent

    data_dir = project_dir / "data"
    if (
        (data_dir / "peets_nutrition.json").exists()
        and (data_dir / "peets_recipes.json").exists()
    ):
        return data_dir

    return project_dir


def load_json_files(data_dir=None):
    """Load the actual Peet's nutrition and recipe data."""
    if data_dir is None:
        data_dir = get_data_directory()

    data_dir = Path(data_dir)

    with open(data_dir / "peets_nutrition.json", encoding="utf-8") as file:
        nutrition_data = json.load(file)

    with open(data_dir / "peets_recipes.json", encoding="utf-8") as file:
        recipe_data = json.load(file)

    return nutrition_data, recipe_data


def map_nutrients(json_nutrients, ingredient=False):
    """
    Convert JSON nutrient keys to SQLAlchemy model column names.

    Ingredient nutrient columns have defaults, so missing values become 0.
    OfficialNutrition values can be None when the source has no value.
    """
    values = {}

    for json_key, model_key in NUTRIENT_MAP.items():
        value = json_nutrients.get(json_key)

        if ingredient and value is None:
            value = 0

        values[model_key] = value

    return values


def base_ingredient_name(recipe):
    """Choose an ingredient name for a recipe's unlisted base component."""
    other = recipe["other_component"]
    drink_name = recipe["name"]

    if other.startswith("frappe base"):
        return f"{drink_name} base"

    if other == "drip coffee" or drink_name == "Drip Coffee":
        return "Drip coffee"

    if other == "beverage base":
        return drink_name

    if drink_name == "Peppermint Bark Matcha":
        return "Peppermint bark matcha base"

    known_bases = {
        "chai concentrate": "Chai concentrate",
        "sweetened matcha": "Sweetened matcha",
        "honey": "Honey",
        "cold brew + sweetener": "Cold brew oat latte base",
    }

    if other in known_bases:
        return known_bases[other]

    if other.startswith("Havana"):
        return "Havana flavoring"

    if other.startswith("Black Tie"):
        return "Black Tie base"

    return other


def build_ingredients(nutrition_data, recipe_data):
    """
    Build Ingredient objects and recipe base quantities.

    Returns:
        ingredients: dictionary of ingredient name -> Ingredient object
        base_quantities: recipe key -> (base ingredient name, quantity)
    """
    ingredients = {}

    # Milk ingredients: nutrition is measured per fluid ounce.
    for milk_key, (name, allergens) in MILKS.items():
        per_oz = recipe_data["per_oz_milk_nutrition"][milk_key]

        ingredients[name] = Ingredient(
            name=name,
            category="milk",
            unit="oz",
            allergens=allergens,
            **map_nutrients(per_oz, ingredient=True)
        )

    # Ingredients whose quantities are explicitly counted in recipes.
    for recipe_key, (name, category, unit, allergens) in (
        COUNTED_INGREDIENTS.items()
    ):
        nutrition = recipe_data["ingredient_units"][recipe_key]

        ingredients[name] = Ingredient(
            name=name,
            category=category,
            unit=unit,
            allergens=allergens,
            **map_nutrients(nutrition, ingredient=True)
        )

    # Additional modifiers from the Peet's nutrition data.
    modifiers = {
        modifier["name"]: modifier
        for modifier in nutrition_data["modifiers"]
    }

    for modifier_name, (name, category, unit) in EXTRA_MODIFIERS.items():
        modifier = modifiers[modifier_name]
        allergens = ", ".join(modifier.get("allergens", [])) or None

        ingredients[name] = Ingredient(
            name=name,
            category=category,
            unit=unit,
            allergens=allergens,
            **map_nutrients(modifier["nutrition"], ingredient=True)
        )

    # Group recipes that contain an unlisted base component.
    base_groups = {}

    for recipe in recipe_data["recipes"]:
        if "other_component" in recipe:
            name = base_ingredient_name(recipe)
            base_groups.setdefault(name, []).append(recipe)

    # Use a reference recipe to define one portion of each base.
    # Other sizes are represented by a scaled quantity.
    size_rank = {
        "M": 0,
        "Double": 0,
        None: 1,
        "S": 2,
        "L": 3,
    }

    base_quantities = {}

    for name, recipes in base_groups.items():
        reference_recipe = min(
            recipes,
            key=lambda recipe: size_rank.get(recipe["size"], 4)
        )

        reference_values = [
            reference_recipe["other_component_nutrition"].get(key) or 0
            for key in NUTRIENT_MAP
        ]

        denominator = sum(value ** 2 for value in reference_values)

        for recipe in recipes:
            recipe_values = [
                recipe["other_component_nutrition"].get(key) or 0
                for key in NUTRIENT_MAP
            ]

            if denominator:
                quantity = sum(
                    a * b
                    for a, b in zip(recipe_values, reference_values)
                ) / denominator
            else:
                quantity = 1.0

            recipe_key = (
                recipe["name"],
                recipe["temp"],
                recipe["size"],
            )

            base_quantities[recipe_key] = (name, round(quantity, 3))

        ingredients[name] = Ingredient(
            name=name,
            category="base",
            unit="portion",
            allergens=None,
            **map_nutrients(
                reference_recipe["other_component_nutrition"],
                ingredient=True
            )
        )

    return ingredients, base_quantities


def seed_db(session, data_dir=None):
    """
    Seed the database with Peet's menu drinks, ingredients,
    ingredient lists, and official nutrition.

    Does not create users, favorites, or custom drinks.
    Run this against an empty database.
    """
    nutrition_data, recipe_data = load_json_files(data_dir)

    # Avoid accidentally inserting duplicate menu data.
    if (
        session.query(Drink.id).first()
        or session.query(Ingredient.id).first()
    ):
        raise ValueError(
            "The database already contains drinks or ingredients. "
            "Use an empty database before running seed_db()."
        )

    ingredients, base_quantities = build_ingredients(
        nutrition_data,
        recipe_data
    )

    # Insert ingredients first so IngredientList can reference their IDs.
    session.add_all(ingredients.values())
    session.flush()

    recipe_by_key = {
        (recipe["name"], recipe["temp"], recipe["size"]): recipe
        for recipe in recipe_data["recipes"]
    }

    drinks = []
    official_nutrition_rows = []
    ingredient_list_rows = []

    for beverage in nutrition_data["beverages"]:
        name = beverage["name"]
        recipe_name = RECIPE_NAME_ALIASES.get(name, name)

        recipe_key = (
            recipe_name,
            beverage["temp"],
            beverage["size"],
        )

        if recipe_key not in recipe_by_key:
            raise ValueError(
                f"No recipe found for {name}, "
                f"{beverage['temp']}, {beverage['size']}"
            )

        recipe = recipe_by_key[recipe_key]

        drink = Drink(
            name=recipe_name,
            temperature=beverage["temp"],
            size=beverage["size"] or "One size",
            milk=beverage["milk"],
            is_default_milk=beverage["is_default_milk"],
            is_custom=False,
            is_seasonal=beverage["seasonal"],
            created_by=None,
        )

        drinks.append(drink)

        # Collect the ingredients used in this drink.
        # A dictionary lets us combine duplicate ingredients before
        # creating IngredientList rows.
        drink_ingredients = {}

        milk_key = beverage["milk"]

        if milk_key in MILKS and recipe.get("milk_oz"):
            milk_name = MILKS[milk_key][0]
            drink_ingredients[milk_name] = (
                recipe["milk_oz"],
                "oz"
            )

        for recipe_field, (ingredient_name, _, unit, _) in (
            COUNTED_INGREDIENTS.items()
        ):
            quantity = recipe.get(recipe_field)

            if not quantity:
                continue

            # Some label rows explicitly omit whipped cream for a milk.
            if (
                recipe_field == "whipped_cream"
                and milk_key in recipe.get("no_whip_on_label_for", [])
            ):
                continue

            if ingredient_name in drink_ingredients:
                old_quantity, old_unit = drink_ingredients[ingredient_name]
                drink_ingredients[ingredient_name] = (
                    old_quantity + quantity,
                    old_unit
                )
            else:
                drink_ingredients[ingredient_name] = (quantity, unit)

        # Add the recipe's unlisted base component, if it has one.
        if recipe_key in base_quantities:
            base_name, quantity = base_quantities[recipe_key]

            if quantity > 0:
                if base_name in drink_ingredients:
                    old_quantity, old_unit = drink_ingredients[base_name]
                    drink_ingredients[base_name] = (
                        old_quantity + quantity,
                        old_unit
                    )
                else:
                    drink_ingredients[base_name] = (
                        quantity,
                        "portion"
                    )

        # Save the drink's ingredient relationships.
        for ingredient_name, (quantity, unit) in drink_ingredients.items():
            ingredient_list_rows.append(
                IngredientList(
                    drink=drink,
                    ingredient=ingredients[ingredient_name],
                    quantity=quantity,
                    unit=unit,
                )
            )

        # Save the published Peet's nutrition label.
        official_nutrition_rows.append(
            (drink, beverage)
        )

    # Flush drinks to assign IDs before creating official nutrition rows.
    session.add_all(drinks)
    session.flush()

    session.add_all(ingredient_list_rows)

    for drink, beverage in official_nutrition_rows:
        session.add(
            OfficialNutrition(
                drink_id=drink.id,
                allergen_statement=beverage.get("allergen_statement"),
                **map_nutrients(beverage["nutrition"])
            )
        )

    session.commit()

    print(
        f"Seeded {len(ingredients)} ingredients "
        f"and {len(drinks)} Peet's menu drinks."
    )


if __name__ == "__main__":
    from database import init_db, SessionLocal

    init_db()
    session = SessionLocal()

    try:
        seed_db(session)
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()
