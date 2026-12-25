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

// filter.php sends only these three fields for each meal.
interface FilterResponse {
  meals: Pick<ApiMeal, "idMeal" | "strMeal" | "strMealThumb">[] | null;
}

// list.php?c=list uses the same `meals` key, but each entry is only a category name.
interface CategoriesResponse {
  meals: { strCategory: string }[] | null;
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
  const response = await fetch(`${API_URL}/search.php?s=${encodeURIComponent(term)}`);
  // fetch only rejects on network failure, so HTTP errors are checked here.
  if (!response.ok) {
    throw new Error(`Search failed with status ${response.status}`);
  }

  const data: MealsResponse = await response.json();
  return data.meals?.map(toMeal) ?? [];
}

async function loadCategories(): Promise<void> {
  try {
    const response = await fetch(`${API_URL}/list.php?c=list`);
    if (!response.ok) {
      throw new Error(`Category list failed with status ${response.status}`);
    }

    const data: CategoriesResponse = await response.json();
    const select = document.querySelector<HTMLSelectElement>("#category-select");
    if (!select) return;

    for (const { strCategory } of data.meals ?? []) {
      select.add(new Option(strCategory, strCategory));
    }
  } catch (error) {
    console.error(error);
    setStatus("Could not load categories. Please refresh the page.");
  }
}

async function mealsByCategory(category: string): Promise<Meal[]> {
  const response = await fetch(`${API_URL}/filter.php?c=${encodeURIComponent(category)}`);
  if (!response.ok) {
    throw new Error(`Category filter failed with status ${response.status}`);
  }

  const data: FilterResponse = await response.json();
  // filter.php returns only id, name and thumbnail. The category is the one we
  // asked for; the other fields stay empty to avoid one extra request per meal.
  return (
    data.meals?.map((raw) => ({
      id: raw.idMeal,
      name: raw.strMeal,
      category,
      area: "",
      thumbnail: raw.strMealThumb ?? "",
      instructions: "",
      ingredients: [],
    })) ?? []
  );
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

// ---------- Page load ----------

loadCategories();