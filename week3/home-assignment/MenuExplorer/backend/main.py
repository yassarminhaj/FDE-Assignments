"""Small menu API: saved dishes are kept in menu.json next to this file."""

import json
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

MENU_FILE = Path(__file__).with_name("menu.json")

app = FastAPI(title="Menu API")

# The page runs on a different port from this API, so the browser needs CORS.
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:8080",
        "http://127.0.0.1:8080",
        "http://localhost:5500",
        "http://127.0.0.1:5500",
    ],
    allow_methods=["GET", "POST", "DELETE"],
    allow_headers=["Content-Type"],
)


class SavedMeal(BaseModel):
    meal_id: str
    name: str
    category: str
    area: str
    thumbnail: str
    ingredients: list[str]


def read_menu() -> list[SavedMeal]:
    if not MENU_FILE.exists():
        return []
    data = json.loads(MENU_FILE.read_text(encoding="utf-8"))
    return [SavedMeal(**item) for item in data]


def write_menu(menu: list[SavedMeal]) -> None:
    data = [meal.model_dump() for meal in menu]
    MENU_FILE.write_text(json.dumps(data, indent=2), encoding="utf-8")


@app.get("/menu")
def get_menu() -> list[SavedMeal]:
    return read_menu()


@app.post("/menu", status_code=201)
def add_meal(meal: SavedMeal) -> SavedMeal:
    menu = read_menu()
    if any(saved.meal_id == meal.meal_id for saved in menu):
        raise HTTPException(status_code=409, detail="Meal is already on the menu")
    menu.append(meal)
    write_menu(menu)
    return meal


@app.delete("/menu/{meal_id}", status_code=204)
def delete_meal(meal_id: str) -> None:
    menu = read_menu()
    remaining = [saved for saved in menu if saved.meal_id != meal_id]
    if len(remaining) == len(menu):
        raise HTTPException(status_code=404, detail="Meal is not on the menu")
    write_menu(remaining)
