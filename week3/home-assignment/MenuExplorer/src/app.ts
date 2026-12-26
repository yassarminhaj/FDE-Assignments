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

// The meals currently on screen, so a button click can find its meal by id.
const shownMeals = new Map<string, Meal>();

function setStatus(message: string): void {
  const status = document.querySelector<HTMLParagraphElement>("#status");
  if (status) status.textContent = message;
}

// API text goes in through textContent, never innerHTML, so it cannot inject markup.
function createElement<K extends keyof HTMLElementTagNameMap>(
  tag: K,
  text = "",
  className = "",
): HTMLElementTagNameMap[K] {
  const element = document.createElement(tag);
  element.textContent = text;
  element.className = className;
  return element;
}

function createActionButton(label: string, action: "save" | "details", id: string): HTMLButtonElement {
  const button = createElement("button", label, action === "details" ? "secondary" : "");
  button.type = "button";
  button.dataset.action = action;
  button.dataset.id = id;
  return button;
}

function createCard(meal: Meal): HTMLElement {
  const image = createElement("img");
  image.src = meal.thumbnail;
  image.alt = meal.name;

  const actions = createElement("div", "", "card-actions");
  actions.append(
    createActionButton("Save", "save", meal.id),
    createActionButton("Details", "details", meal.id),
  );

  const body = createElement("div", "", "card-body");
  body.append(
    createElement("h2", meal.name),
    createElement("p", [meal.category, meal.area].filter(Boolean).join(" \u00b7 "), "card-meta"),
    actions,
  );

  const card = createElement("article", "", "card");
  card.append(image, body);
  return card;
}

function renderMeals(meals: Meal[]): void {
  shownMeals.clear();
  for (const meal of meals) {
    shownMeals.set(meal.id, meal);
  }
  document.querySelector("#results")?.replaceChildren(...meals.map(createCard));
}

// Counts searches, so a slow earlier response cannot overwrite a newer one.
let latestSearch = 0;

// Runs any meal request and shows its loading, empty, success or error state.
async function showMeals(load: () => Promise<Meal[]>): Promise<void> {
  const search = ++latestSearch;
  renderMeals([]);
  setStatus("Loading...");

  try {
    const meals = await load();
    if (search !== latestSearch) return;
    renderMeals(meals);
    setStatus(meals.length === 0 ? "No meals found." : "");
  } catch (error) {
    if (search !== latestSearch) return;
    console.error(error);
    setStatus("Could not load meals. Check your connection and try again.");
  }
}

// filter.php results have no ingredients or instructions, so fetch them on demand.
async function lookupMeal(id: string): Promise<Meal> {
  const response = await fetch(`${API_URL}/lookup.php?i=${encodeURIComponent(id)}`);
  if (!response.ok) {
    throw new Error(`Lookup failed with status ${response.status}`);
  }

  const data: MealsResponse = await response.json();
  const raw = data.meals?.[0];
  if (!raw) {
    throw new Error(`No meal with id ${id}`);
  }
  return toMeal(raw);
}

// Counts detail views, for the same reason as latestSearch.
let latestDetails = 0;

async function showDetails(meal: Meal): Promise<void> {
  const dialog = document.querySelector<HTMLDialogElement>("#details");
  const title = document.querySelector("#details-title");
  const body = document.querySelector("#details-body");
  if (!dialog || !title || !body) return;

  const details = ++latestDetails;
  title.textContent = meal.name;
  body.replaceChildren(createElement("p", "Loading..."));
  dialog.showModal();

  try {
    const full = meal.instructions ? meal : await lookupMeal(meal.id);
    if (details !== latestDetails) return;

    const list = createElement("ul");
    list.append(...full.ingredients.map((ingredient) => createElement("li", ingredient)));

    body.replaceChildren(
      createElement("h3", "Ingredients"),
      list,
      createElement("h3", "Instructions"),
      createElement("p", full.instructions, "instructions"),
    );
  } catch (error) {
    if (details !== latestDetails) return;
    console.error(error);
    body.replaceChildren(createElement("p", "Could not load the details. Please try again."));
  }
}

// ---------- Part 5: events and POST ----------

// The body of POST /menu. It must match the SavedMeal model in backend/main.py.
interface SavedMeal {
  meal_id: string;
  name: string;
  category: string;
  area: string;
  thumbnail: string;
  ingredients: string[];
}

const UNREACHABLE_MESSAGE = "The menu server is not reachable. Is the backend running?";

let messageTimer: number | undefined;

// Save and menu messages float over the page, so they are visible after scrolling.
function showMessage(message: string): void {
  const box = document.querySelector("#save-message");
  if (!box) return;

  box.textContent = message;
  clearTimeout(messageTimer);
  messageTimer = setTimeout(() => (box.textContent = ""), 4000);
}

async function saveToMenu(meal: Meal): Promise<void> {
  // filter.php results lack area and ingredients, so look them up before saving.
  let full: Meal;
  try {
    full = meal.instructions ? meal : await lookupMeal(meal.id);
  } catch (error) {
    console.error(error);
    showMessage("Could not load this dish, so it was not saved. Please try again.");
    return;
  }

  const body: SavedMeal = {
    meal_id: full.id,
    name: full.name,
    category: full.category,
    area: full.area,
    thumbnail: full.thumbnail,
    ingredients: full.ingredients,
  };

  let response: Response;
  try {
    response = await fetch(`${BACKEND_URL}/menu`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(body),
    });
  } catch (error) {
    console.error(error);
    showMessage(UNREACHABLE_MESSAGE);
    return;
  }

  if (response.status === 201) {
    showMessage(`Saved ${full.name} to your menu.`);
  } else if (response.status === 409) {
    showMessage(`${full.name} is already on your menu.`);
  } else {
    showMessage(`The menu server could not save ${full.name}. Please try again.`);
    return;
  }

  // Reload, so the panel matches what the server holds.
  await loadMenu();
}

async function loadMenu(): Promise<void> {
  try {
    const response = await fetch(`${BACKEND_URL}/menu`);
    if (!response.ok) {
      throw new Error(`Menu load failed with status ${response.status}`);
    }

    const menu: SavedMeal[] = await response.json();
    document
      .querySelector("#my-menu")
      ?.replaceChildren(...menu.map((saved) => createElement("li", saved.name)));
  } catch (error) {
    console.error(error);
    // fetch rejects with a TypeError when the server cannot be reached.
    showMessage(error instanceof TypeError ? UNREACHABLE_MESSAGE : "Could not load your menu.");
  }
}

// ONE delegated click listener for every card button.
document.querySelector("#results")?.addEventListener("click", async (event) => {
  if (!(event.target instanceof HTMLButtonElement)) return;

  const { action, id = "" } = event.target.dataset;
  const meal = shownMeals.get(id);
  if (!meal) return;

  if (action === "details") {
    showDetails(meal);
  } else if (action === "save") {
    // Disabled while saving, so a double click cannot send two POSTs.
    const button = event.target;
    button.disabled = true;
    await saveToMenu(meal);
    button.disabled = false;
  }
});

// The submit event covers both the Search button and the Enter key.
document.querySelector<HTMLFormElement>("#search-form")?.addEventListener("submit", async (event) => {
  event.preventDefault();

  const term = document.querySelector<HTMLInputElement>("#search-input")?.value.trim() ?? "";
  const category = document.querySelector<HTMLSelectElement>("#category-select")?.value ?? "";

  if (!term && !category) {
    setStatus("Enter a dish name or choose a category.");
    return;
  }

  // While the button is disabled, neither a click nor Enter can submit again.
  const button = document.querySelector<HTMLButtonElement>("#search-form button");
  if (button) button.disabled = true;
  await showMeals(() => (term ? searchMeals(term) : mealsByCategory(category)));
  if (button) button.disabled = false;
});

document.querySelector<HTMLSelectElement>("#category-select")?.addEventListener("change", (event) => {
  const category = (event.target as HTMLSelectElement).value;
  if (!category) return;

  // A leftover search term would take priority on the next Search, so clear it.
  const input = document.querySelector<HTMLInputElement>("#search-input");
  if (input) input.value = "";
  showMeals(() => mealsByCategory(category));
});

// ---------- Page load ----------

loadCategories();
loadMenu();
