"""
The database tables, as SQLAlchemy model classes.

    User             login accounts
    Ingredient       nutrition is per one `unit` (oz, pump, shot, serving, scoop, portion)
    Drink            Peet's menu drinks (is_custom=False) and users' DIY drinks (is_custom=True)
    IngredientList   drink <-> ingredient, with quantity + unit
    Favorite         user <-> drink, many-to-many
    OfficialNutrition  Peet's published label numbers, menu drinks only

Units: calories & cals_from_fat in kcal; cholesterol & sodium in mg; everything else in g.
"""

from datetime import datetime
from typing import Optional

from sqlalchemy import CheckConstraint, ForeignKey, Index, String, UniqueConstraint, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from database import Base

NUTRIENTS = ["calories", "cals_from_fat", "total_fat", "saturated_fat", "trans_fat", "cholesterol",
             "sodium", "carbohydrates", "dietary_fiber", "sugar", "protein"]


class User(Base):
    __tablename__ = "user"

    id: Mapped[int] = mapped_column(primary_key=True)
    username: Mapped[str] = mapped_column(String(50), unique=True)
    password: Mapped[str] = mapped_column(String(200))

    # Deleting a user deletes their DIY drinks and their favorites.
    diy_drinks: Mapped[list["Drink"]] = relationship(
        back_populates="creator", cascade="all, delete-orphan", passive_deletes=True)
    favorites: Mapped[list["Favorite"]] = relationship(
        back_populates="user", cascade="all, delete-orphan", passive_deletes=True)

    @property
    def favorite_drinks(self) -> list["Drink"]:
        return [f.drink for f in self.favorites]

    def __repr__(self):
        return f"<User {self.id} {self.username}>"


class Ingredient(Base):
    __tablename__ = "ingredient"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(100), unique=True)
    category: Mapped[str] = mapped_column(String(20))   # milk, espresso, syrup, sauce, topping, add-in, base
    unit: Mapped[str] = mapped_column(String(20))       # what one serving of the numbers below is
    allergens: Mapped[Optional[str]] = mapped_column(String(100))

    calories: Mapped[float] = mapped_column(default=0)
    cals_from_fat: Mapped[float] = mapped_column(default=0)
    total_fat: Mapped[float] = mapped_column(default=0)
    saturated_fat: Mapped[float] = mapped_column(default=0)
    trans_fat: Mapped[float] = mapped_column(default=0)
    cholesterol: Mapped[float] = mapped_column(default=0)
    sodium: Mapped[float] = mapped_column(default=0)
    carbohydrates: Mapped[float] = mapped_column(default=0)
    dietary_fiber: Mapped[float] = mapped_column(default=0)
    sugar: Mapped[float] = mapped_column(default=0)
    protein: Mapped[float] = mapped_column(default=0)

    used_in: Mapped[list["IngredientList"]] = relationship(back_populates="ingredient")

    def __repr__(self):
        return f"<Ingredient {self.id} {self.name} per {self.unit}>"


class Drink(Base):
    __tablename__ = "drink"
    __table_args__ = (
        CheckConstraint("is_custom = 0 OR created_by IS NOT NULL", name="custom_needs_creator"),
        Index("idx_drink_lookup", "name", "temperature", "size", "milk"),
        Index("idx_drink_default", "name", "temperature", "size", "is_default_milk"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(100))
    temperature: Mapped[str] = mapped_column(String(10))            # hot, iced, frappe
    size: Mapped[str] = mapped_column(String(20))                   # S, M, L, Kid's, Single, Double, Triple, Traditional, One size
    milk: Mapped[Optional[str]] = mapped_column(String(20))         # None when the drink has no milk
    is_default_milk: Mapped[bool] = mapped_column(default=False)    # the version you get if you don't pick a milk
    is_custom: Mapped[bool] = mapped_column(default=False)
    is_seasonal: Mapped[bool] = mapped_column(default=False)
    created_by: Mapped[Optional[int]] = mapped_column(ForeignKey("user.id", ondelete="CASCADE"), index=True)

    creator: Mapped[Optional[User]] = relationship(back_populates="diy_drinks")
    ingredients: Mapped[list["IngredientList"]] = relationship(
        back_populates="drink", cascade="all, delete-orphan", passive_deletes=True)
    official: Mapped[Optional["OfficialNutrition"]] = relationship(
        back_populates="drink", cascade="all, delete-orphan", passive_deletes=True)
    favorited_by: Mapped[list["Favorite"]] = relationship(
        back_populates="drink", cascade="all, delete-orphan", passive_deletes=True)

    def computed_nutrition(self) -> dict:
        """Sum of quantity x per-unit nutrition over this drink's ingredient list."""
        totals = dict.fromkeys(NUTRIENTS, 0.0)
        for line in self.ingredients:
            for n in NUTRIENTS:
                totals[n] += line.quantity * getattr(line.ingredient, n)
        return {n: round(v, 1) for n, v in totals.items()}

    def nutrition(self) -> dict:
        """Peet's official label for menu drinks; computed numbers for DIY drinks."""
        if self.official is not None:
            return {"source": "official", **{n: getattr(self.official, n) for n in NUTRIENTS}}
        return {"source": "computed", **self.computed_nutrition()}

    def __repr__(self):
        return f"<Drink {self.id} {self.name} {self.temperature} {self.size} {self.milk}>"


class IngredientList(Base):
    __tablename__ = "ingredient_list"
    __table_args__ = (
        UniqueConstraint("drink_id", "ingredient_id"),
        CheckConstraint("quantity > 0", name="positive_quantity"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    drink_id: Mapped[int] = mapped_column(ForeignKey("drink.id", ondelete="CASCADE"), index=True)
    ingredient_id: Mapped[int] = mapped_column(ForeignKey("ingredient.id"))
    quantity: Mapped[float]
    unit: Mapped[str] = mapped_column(String(20))

    drink: Mapped[Drink] = relationship(back_populates="ingredients")
    ingredient: Mapped[Ingredient] = relationship(back_populates="used_in")

    def __repr__(self):
        return f"<IngredientList {self.quantity:g} {self.unit} of ingredient {self.ingredient_id} in drink {self.drink_id}>"


class Favorite(Base):
    """Replaces user.fav_drink_id so a user can have many favorites."""
    __tablename__ = "favorite"

    user_id: Mapped[int] = mapped_column(ForeignKey("user.id", ondelete="CASCADE"), primary_key=True)
    drink_id: Mapped[int] = mapped_column(ForeignKey("drink.id", ondelete="CASCADE"), primary_key=True)

    user: Mapped[User] = relationship(back_populates="favorites")
    drink: Mapped[Drink] = relationship(back_populates="favorited_by")


class OfficialNutrition(Base):
    """Peet's published label numbers for one menu drink. Values can be blank on the label."""
    __tablename__ = "official_nutrition"

    drink_id: Mapped[int] = mapped_column(ForeignKey("drink.id", ondelete="CASCADE"), primary_key=True)
    calories: Mapped[Optional[float]]
    cals_from_fat: Mapped[Optional[float]]
    total_fat: Mapped[Optional[float]]
    saturated_fat: Mapped[Optional[float]]
    trans_fat: Mapped[Optional[float]]
    cholesterol: Mapped[Optional[float]]
    sodium: Mapped[Optional[float]]
    carbohydrates: Mapped[Optional[float]]
    dietary_fiber: Mapped[Optional[float]]
    sugar: Mapped[Optional[float]]
    protein: Mapped[Optional[float]]
    allergen_statement: Mapped[Optional[str]] = mapped_column(String(200))

    drink: Mapped[Drink] = relationship(back_populates="official")