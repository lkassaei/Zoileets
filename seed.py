#!/usr/bin/env python3
"""
seed.py — build and fill the Peet's nutrition database (SQLite).

    python seed.py                 # creates peets.db from data/*.json, with demo users
    python seed.py --no-demo       # Peet's menu + ingredients only
    python seed.py --db other.db --data path/to/data

Tables (follows the ER diagram, with the additions noted in each table's comment):
    ingredient          one row per ingredient, nutrition is per 1 `unit`
    drink               every drink: Peet's menu items (is_custom = 0) and users' DIY drinks (is_custom = 1)
    ingredient_list     drink <-> ingredient with quantity + unit  (N:1 to both)
    user                login accounts 
    favorite            user <-> drink, many-to-many
    official_nutrition  Peet's published label numbers for menu drinks (one row per menu drink)
    drink_nutrition     VIEW: nutrition of ANY drink, computed by summing its ingredient_list

Data files (in --data):
    peets_nutrition.json   the Peet's PDF as JSON (label nutrition per drink/size/milk)
    peets_recipes.json     milk oz, shots, pumps, etc. backed out of the labels

Running it again rebuilds the database from scratch.
"""
import argparse
import hmac
import json
import secrets
import sqlite3
from pathlib import Path

# Column names used in the database, in order, and the matching keys in the JSON files
NUTRIENTS = ["calories", "cals_from_fat", "total_fat", "saturated_fat", "trans_fat", "cholesterol",
             "sodium", "carbohydrates", "dietary_fiber", "sugar", "protein"]
JSON_KEYS = ["calories", "fat_calories", "fat_g", "saturated_fat_g", "trans_fat_g", "cholesterol_mg",
             "sodium_mg", "carbs_g", "fiber_g", "sugar_g", "protein_g"]
# Units: calories & cals_from_fat in kcal; cholesterol & sodium in mg; everything else in g.

NUTRIENT_COLS = ",\n    ".join(f"{n} REAL NOT NULL DEFAULT 0" for n in NUTRIENTS)
LABEL_COLS = ",\n    ".join(f"{n} REAL" for n in NUTRIENTS)   # labels can have blanks
SUM_COLS = ",\n    ".join(f"ROUND(COALESCE(SUM(il.quantity * i.{n}), 0), 1) AS {n}" for n in NUTRIENTS)

SCHEMA = f"""
PRAGMA foreign_keys = ON;

DROP VIEW  IF EXISTS drink_nutrition;
DROP TABLE IF EXISTS favorite;
DROP TABLE IF EXISTS official_nutrition;
DROP TABLE IF EXISTS ingredient_list;
DROP TABLE IF EXISTS drink;
DROP TABLE IF EXISTS ingredient;
DROP TABLE IF EXISTS user;

CREATE TABLE user (
    id            INTEGER PRIMARY KEY,
    username      TEXT NOT NULL UNIQUE,
    password      TEXT NOT NULL,       
    created_at    TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

-- Added vs. ER diagram: category, unit, source, allergens.
-- `unit` says what one serving of the nutrition numbers is (oz, pump, shot, ...).
CREATE TABLE ingredient (
    id        INTEGER PRIMARY KEY,
    name      TEXT NOT NULL UNIQUE,
    category  TEXT NOT NULL,                  -- milk, espresso, syrup, sauce, topping, add-in, base
    unit      TEXT NOT NULL,
    source    TEXT NOT NULL,                  -- 'peets_pdf' = listed in the PDF; 'derived' = backed out of labels
    allergens TEXT,
    {NUTRIENT_COLS}
);

-- Added vs. ER diagram: milk, is_custom, is_seasonal, created_by, created_at.
-- Menu drinks have one row per name + temperature + size + milk, so every
-- choice a customer can make maps to exactly one row.
CREATE TABLE drink (
    id          INTEGER PRIMARY KEY,
    name        TEXT NOT NULL,
    temperature TEXT NOT NULL,                -- hot, iced, frappe
    size        TEXT NOT NULL,                -- S, M, L, Kid's, Single, Double, Triple, Traditional, One size
    milk        TEXT,                         -- NULL when the drink has no milk
    is_custom   INTEGER NOT NULL DEFAULT 0,   -- 1 = DIY drink made by a user
    is_seasonal INTEGER NOT NULL DEFAULT 0,
    created_by  INTEGER REFERENCES user(id) ON DELETE CASCADE,   -- NULL for Peet's menu drinks
    created_at  TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CHECK (is_custom = 0 OR created_by IS NOT NULL)
);
CREATE INDEX idx_drink_lookup ON drink(name, temperature, size, milk);
CREATE INDEX idx_drink_creator ON drink(created_by);

CREATE TABLE ingredient_list (
    id            INTEGER PRIMARY KEY,
    drink_id      INTEGER NOT NULL REFERENCES drink(id) ON DELETE CASCADE,
    ingredient_id INTEGER NOT NULL REFERENCES ingredient(id),
    quantity      REAL NOT NULL CHECK (quantity > 0),
    unit          TEXT NOT NULL,
    UNIQUE (drink_id, ingredient_id)
);
CREATE INDEX idx_il_drink ON ingredient_list(drink_id);

-- Replaces user.fav_drink_id so a user can have many favorites.
CREATE TABLE favorite (
    user_id    INTEGER NOT NULL REFERENCES user(id) ON DELETE CASCADE,
    drink_id   INTEGER NOT NULL REFERENCES drink(id) ON DELETE CASCADE,
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (user_id, drink_id)
);

-- Peet's published numbers for menu drinks. Show these for menu drinks;
-- DIY drinks use the drink_nutrition view instead.
CREATE TABLE official_nutrition (
    drink_id           INTEGER PRIMARY KEY REFERENCES drink(id) ON DELETE CASCADE,
    {LABEL_COLS},
    allergen_statement TEXT
);

-- Nutrition for any drink (menu or DIY) = sum of quantity x per-unit nutrition.
CREATE VIEW drink_nutrition AS
SELECT d.id AS drink_id,
    {SUM_COLS}
FROM drink d
LEFT JOIN ingredient_list il ON il.drink_id = d.id
LEFT JOIN ingredient i      ON i.id = il.ingredient_id
GROUP BY d.id;
"""

MILKS = {  # recipe key -> (ingredient name, allergens)
    "2%": ("2% milk", "milk"),
    "nonfat": ("Nonfat milk", "milk"),
    "whole": ("Whole milk", "milk"),
    "almond": ("Califia almond milk", "almonds"),
    "oat": ("Chobani barista oat milk", None),
    "ripple": ("Ripple barista milk", None),
}

# recipe count key -> (ingredient name, category, unit, source, allergens)
COUNTED = {
    "espresso_shots": ("Espresso Forte shot", "espresso", "shot", "derived", None),
    "monin_syrup_pumps": ("Monin syrup", "syrup", "pump", "peets_pdf", None),
    "monin_sf_syrup_pumps": ("Monin sugar-free syrup", "syrup", "pump", "peets_pdf", None),
    "caramel_sauce_pumps": ("Caramel sauce", "sauce", "pump", "peets_pdf", "milk"),
    "chocolate_sauce_pumps": ("Chocolate sauce", "sauce", "pump", "peets_pdf", "milk"),
    "white_chocolate_sauce_pumps": ("White chocolate sauce", "sauce", "pump", "peets_pdf", "milk"),
    "simple_syrup_pumps": ("Peet's simple syrup", "syrup", "pump", "peets_pdf", None),
    "puree_pumps": ("Fruit puree", "syrup", "pump", "peets_pdf", None),
    "whipped_cream": ("Whipped cream", "topping", "serving", "peets_pdf", "milk"),
    "whey_protein_scoops": ("Whey protein powder", "add-in", "scoop", "peets_pdf", "milk"),
    "peppermint_crunchies": ("Peppermint crunchies", "topping", "serving", "peets_pdf", None),
}

# Extra PDF add-ins that no menu recipe uses but DIY drinks can.
EXTRA_PDF_ITEMS = {
    "Monin Passion Fruit Puree - 1 pump": ("Passion fruit puree", "syrup", "pump"),
    "Mint Matcha Dream Top - as modifier": ("Mint matcha dream top", "topping", "serving"),
    "Vanilla Dream Top - as modifier": ("Vanilla dream top", "topping", "serving"),
}

# The PDF has a stray "Flavored Mocha" row that is really Hazelnut Mocha, almond, Large.
NAME_ALIASES = {"Flavored Mocha": "Hazelnut Mocha"}


def base_ingredient_name(recipe: dict) -> str:
    """Name for the unlisted part of a drink (chai concentrate, frappe base, ...)."""
    other = recipe["other_component"]
    if other.startswith("frappe base"):
        return f"{recipe['name']} base"
    if other == "drip coffee" or recipe["name"] == "Drip Coffee":
        return "Drip coffee"
    if other == "beverage base":
        return recipe["name"]
    if recipe["name"] == "Peppermint Bark Matcha":
        return "Peppermint bark matcha base"
    return {
        "chai concentrate": "Chai concentrate",
        "sweetened matcha": "Sweetened matcha",
        "honey": "Honey",
        "cold brew + sweetener": "Cold brew oat latte base",
    }.get(other) or ("Havana flavoring" if other.startswith("Havana") else
                     "Black Tie base" if other.startswith("Black Tie") else other)


def nutr(d: dict, keys=JSON_KEYS):
    return [d.get(k) for k in keys]


def build_ingredients(nutrition: dict, recipes: dict):
    """Return {name: row-dict} and {(drink name, temp, size): (base ingredient name, quantity)}."""
    ingredients = {}

    for key, (name, allergens) in MILKS.items():
        per_oz = recipes["per_oz_milk_nutrition"][key]
        ingredients[name] = dict(category="milk", unit="oz", source="derived", allergens=allergens,
                                 values=[round(v, 3) for v in nutr(per_oz)])

    for key, (name, cat, unit, source, allergens) in COUNTED.items():
        vals = recipes["ingredient_units"][key]
        ingredients[name] = dict(category=cat, unit=unit, source=source, allergens=allergens,
                                 values=[round(v, 3) for v in nutr(vals)])

    mods = {m["name"]: m for m in nutrition["modifiers"]}
    for pdf_name, (name, cat, unit) in EXTRA_PDF_ITEMS.items():
        m = mods[pdf_name]
        allergens = ", ".join(m["allergens"]) or None
        ingredients[name] = dict(category=cat, unit=unit, source="peets_pdf", allergens=allergens,
                                 values=nutr(m["nutrition"]))

    # Unlisted bases: one ingredient per base, nutrition per "portion" = the medium (or only) size;
    # other sizes use a scaled quantity fitted by least squares.
    groups = {}
    for r in recipes["recipes"]:
        if "other_component" in r:
            groups.setdefault(base_ingredient_name(r), []).append(r)

    size_rank = {"M": 0, "Double": 0, None: 1, "S": 2, "L": 3}
    base_qty = {}
    for name, rs in groups.items():
        ref = min(rs, key=lambda r: size_rank.get(r["size"], 4))
        u = nutr(ref["other_component_nutrition"])
        u = [v or 0.0 for v in u]
        denom = sum(x * x for x in u)
        for r in rs:
            v = [x or 0.0 for x in nutr(r["other_component_nutrition"])]
            q = (sum(a * b for a, b in zip(v, u)) / denom) if denom else 1.0
            base_qty[(r["name"], r["temp"], r["size"])] = (name, round(q, 3))
        ingredients[name] = dict(category="base", unit="portion", source="derived", allergens=None,
                                 values=[round(x, 2) for x in u])
    return ingredients, base_qty

# ---------------------------------------------------------------- seeding

def seed_menu(conn, nutrition: dict, recipes: dict):
    ingredients, base_qty = build_ingredients(nutrition, recipes)
    cols = ", ".join(NUTRIENTS)
    marks = ", ".join("?" * len(NUTRIENTS))
    ing_id = {}
    for name, row in ingredients.items():
        cur = conn.execute(
            f"INSERT INTO ingredient (name, category, unit, source, allergens, {cols}) "
            f"VALUES (?, ?, ?, ?, ?, {marks})",
            (name, row["category"], row["unit"], row["source"], row["allergens"],
             *[v if v is not None else 0 for v in row["values"]]))
        ing_id[name] = cur.lastrowid

    recipe_by_key = {(r["name"], r["temp"], r["size"]): r for r in recipes["recipes"]}
    seen = set()
    n_drinks = 0
    for b in nutrition["beverages"]:
        name = NAME_ALIASES.get(b["name"], b["name"])
        key = (name, b["temp"], b["size"])
        uniq = (*key, b["milk"])
        if uniq in seen:
            continue
        seen.add(uniq)
        recipe = recipe_by_key[key]

        cur = conn.execute(
            "INSERT INTO drink (name, temperature, size, milk, is_custom, is_seasonal) VALUES (?, ?, ?, ?, 0, ?)",
            (name, b["temp"], b["size"] or "One size", b["milk"], int(b["seasonal"])))
        drink_id = cur.lastrowid
        n_drinks += 1

        items = []
        if b["milk"] in MILKS and recipe.get("milk_oz"):
            items.append((MILKS[b["milk"]][0], recipe["milk_oz"], "oz"))
        for k, (ing_name, _, unit, _, _) in COUNTED.items():
            q = recipe.get(k)
            if not q:
                continue
            if k == "whipped_cream" and b["milk"] in recipe.get("no_whip_on_label_for", []):
                continue  # Peet's label lists this milk version without whip
            items.append((ing_name, q, unit))
        if key in base_qty:
            base_name, q = base_qty[key]
            if q > 0:
                items.append((base_name, q, "portion"))
        conn.executemany(
            "INSERT INTO ingredient_list (drink_id, ingredient_id, quantity, unit) VALUES (?, ?, ?, ?)",
            [(drink_id, ing_id[n], q, u) for n, q, u in items])

        conn.execute(
            f"INSERT INTO official_nutrition (drink_id, {cols}, allergen_statement) VALUES (?, {marks}, ?)",
            (drink_id, *nutr(b["nutrition"]), b["allergen_statement"]))
    return len(ingredients), n_drinks

# ---------------------------------------------------------------- app helpers (import these)

def create_user(conn, username: str, password: str) -> int:
    cur = conn.execute("INSERT INTO user (username, password) VALUES (?, ?)",
                       (username, password))
    return cur.lastrowid


def add_favorite(conn, user_id: int, drink_id: int):
    conn.execute("INSERT OR IGNORE INTO favorite (user_id, drink_id) VALUES (?, ?)", (user_id, drink_id))


def find_drink(conn, name, temperature, size, milk=None) -> int:
    row = conn.execute(
        "SELECT id FROM drink WHERE name = ? AND temperature = ? AND size = ? AND milk IS ? AND is_custom = 0",
        (name, temperature, size, milk)).fetchone()
    if row is None:
        raise LookupError(f"No menu drink {name!r} {temperature} {size} {milk}")
    return row[0]


def create_diy_drink(conn, user_id: int, name: str, temperature: str, size: str, items) -> int:
    """items: list of (ingredient name, quantity) — quantity is in that ingredient's unit.
    Returns the new drink's id. Its nutrition comes from the drink_nutrition view."""
    if not items:
        raise ValueError("A DIY drink needs at least one ingredient")
    rows, milk = [], None
    for ing_name, qty in items:
        if qty <= 0:
            raise ValueError(f"Quantity for {ing_name!r} must be positive")
        r = conn.execute("SELECT id, unit, category FROM ingredient WHERE name = ?", (ing_name,)).fetchone()
        if r is None:
            raise LookupError(f"Unknown ingredient {ing_name!r}")
        rows.append((r[0], qty, r[1]))
        if r[2] == "milk":
            milk = ing_name
    cur = conn.execute(
        "INSERT INTO drink (name, temperature, size, milk, is_custom, created_by) VALUES (?, ?, ?, ?, 1, ?)",
        (name, temperature, size, milk, user_id))
    drink_id = cur.lastrowid
    conn.executemany(
        "INSERT INTO ingredient_list (drink_id, ingredient_id, quantity, unit) VALUES (?, ?, ?, ?)",
        [(drink_id, i, q, u) for i, q, u in rows])
    return drink_id


def get_nutrition(conn, drink_id: int) -> dict:
    """Official Peet's numbers for menu drinks; computed numbers for DIY drinks."""
    cols = ", ".join(NUTRIENTS)
    row = conn.execute(f"SELECT {cols} FROM official_nutrition WHERE drink_id = ?", (drink_id,)).fetchone()
    source = "official"
    if row is None:
        row = conn.execute(f"SELECT {cols} FROM drink_nutrition WHERE drink_id = ?", (drink_id,)).fetchone()
        source = "computed"
    if row is None:
        raise LookupError(f"No drink {drink_id}")
    return {"source": source, **dict(zip(NUTRIENTS, row))}

# ---------------------------------------------------------------- demo data

def seed_demo(conn):
    zoe = create_user(conn, "demo_zoe", "latte67")
    lily = create_user(conn, "demo_lily", "mocha67")
    add_favorite(conn, zoe, find_drink(conn, "Latte", "hot", "M", "oat"))
    add_favorite(conn, zoe, find_drink(conn, "Peppermint Mocha w/ Peppermint Crunchies", "hot", "L", "2%"))
    add_favorite(conn, lily, find_drink(conn, "Iced Matcha Latte", "iced", "M", "almond"))
    diy = create_diy_drink(conn, lily, "Triple-Shot Oat Mocha", "hot", "M", [
        ("Chobani barista oat milk", 11), ("Espresso Forte shot", 3),
        ("Chocolate sauce", 2), ("Whipped cream", 1)])
    add_favorite(conn, lily, diy)
    add_favorite(conn, zoe, diy)
    return diy

# ---------------------------------------------------------------- main

def main():
    ap = argparse.ArgumentParser(description="Create and seed the Peet's nutrition database.")
    ap.add_argument("--db", default="peets.db")
    ap.add_argument("--data", default=str(Path(__file__).with_name("data")))
    ap.add_argument("--no-demo", action="store_true", help="skip demo users, favorites and DIY drink")
    args = ap.parse_args()

    data = Path(args.data)
    nutrition = json.loads((data / "peets_nutrition.json").read_text(encoding="utf-8"))
    recipes = json.loads((data / "peets_recipes.json").read_text(encoding="utf-8"))

    conn = sqlite3.connect(args.db)
    conn.execute("PRAGMA foreign_keys = ON")
    with conn:
        conn.executescript(SCHEMA)
        n_ing, n_drinks = seed_menu(conn, nutrition, recipes)
        diy = None if args.no_demo else seed_demo(conn)

    # How close are ingredient-based numbers to Peet's labels?
    diffs = [abs(a - b) for a, b in conn.execute(
        "SELECT o.calories, n.calories FROM official_nutrition o JOIN drink_nutrition n USING (drink_id)")]
    print(f"Seeded {args.db}: {n_ing} ingredients, {n_drinks} Peet's menu drinks")
    print(f"Ingredient math vs. Peet's labels: mean {sum(diffs) / len(diffs):.1f} kcal off, "
          f"{sum(d <= 15 for d in diffs) / len(diffs):.0%} of drinks within 15 kcal")
    if diy:
        n = get_nutrition(conn, diy)
        print(f"Demo: 2 users, 4 favorites, DIY drink #{diy} = {n['calories']:.0f} kcal ({n['source']})")
    conn.close()


if __name__ == "__main__":
    main()
