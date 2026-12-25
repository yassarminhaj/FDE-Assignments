const API_URL = "https://www.themealdb.com/api/json/v1/1";
const BACKEND_URL = "http://127.0.0.1:8000";

// ---------- Part 2: types ----------

// One meal exactly as TheMealDB sends it.
interface ApiMeal {
  idMeal: string;
  strMeal: string;
  strCategory: string | null;
  strArea: string | null;
  strMealThumb: string | null;
  strInstructions: string | null;
  // strIngredient1..20 and strMeasure1..20. Unused slots are "", spaces or null.
  [key: `strIngredient${number}`]: string | null | undefined;
  [key: `strMeasure${number}`]: string | null | undefined;
}

// One meal as our page uses it.
interface Meal {
  id: string;
  name: string;
  category: string;
  area: string;
  thumbnail: string;
  instructions: string;
  ingredients: string[];
}

// The API sends `meals: null`, not an empty list, when nothing matches.
interface MealsResponse {
  meals: ApiMeal[] | null;
}

function toMeal(raw: ApiMeal): Meal {
  const ingredients: string[] = [];
  for (let slot = 1; slot <= 20; slot++) {
    const ingredient = raw[`strIngredient${slot}`]?.trim();
    if (!ingredient) continue;

    const measure = raw[`strMeasure${slot}`]?.trim();
    ingredients.push(measure ? `${measure} ${ingredient}` : ingredient);
  }

  return {
    id: raw.idMeal,
    name: raw.strMeal,
    category: raw.strCategory ?? "",
    area: raw.strArea ?? "",
    thumbnail: raw.strMealThumb ?? "",
    instructions: raw.strInstructions ?? "",
    ingredients,
  };
}

// ---------- Part 3: fetching (GET) ----------

async function searchMeals(term: string): Promise<Meal[]> {
  // TODO: encodeURIComponent, fetch, check response.ok, handle meals: null.
  throw new Error("TODO Part 3: searchMeals");
}

async function loadCategories(): Promise<void> {
  // TODO: list.php?c=list, then fill #category-select.
}

async function mealsByCategory(category: string): Promise<Meal[]> {
  // TODO: filter.php returns only id, name and thumbnail.
  throw new Error("TODO Part 3: mealsByCategory");
}

// ---------- Part 4: rendering and states ----------

function setStatus(message: string): void {
  // TODO
}

function renderMeals(meals: Meal[]): void {
  // TODO: clear #results, then build one card per meal.
}

function showDetails(meal: Meal): void {
  // TODO: ingredient list and instructions.
}

// ---------- Part 5: events and POST ----------

async function saveToMenu(meal: Meal): Promise<void> {
  // TODO: POST /menu. Handle 201, 409 and network failure separately.
}

async function loadMenu(): Promise<void> {
  // TODO: GET /menu and fill the "My menu" panel.
}

// TODO: listeners for the search form, the category select,
// and ONE delegated click listener on #results.
