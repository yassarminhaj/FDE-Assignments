# Week 3 Homework: Menu Explorer

**Testleaf FDE Program, Week 3 (Days 5 and 6): HTML, CSS, TypeScript, `fetch`, events**
Submit as one zipped project folder. The data is public (TheMealDB, free test key). Nothing here is customer data.

---

## What you are building

A small web page where a customer searches a public recipe database, sees the dishes as cards, and saves the ones they like to **your own FastAPI backend**. It is the front door to the restaurant you built in Week 2.

```
Browser page (HTML + CSS + TypeScript)
   |  GET  (fetch)                      |  POST  (fetch, on a click)
   v                                    v
TheMealDB public API              Your FastAPI  /menu
(search, categories)              (saves the chosen dish)
```

Everything from the last two days is in here: page structure, styling, types, `fetch`, JSON, event listeners, and a POST with a JSON body.

---

## Files in this pack

| File | Purpose |
|---|---|
| `index.html` | Page skeleton with ids the script expects. You complete it. |
| `styles.css` | Starter variables. You write the styling. |
| `src/app.ts` | TypeScript starter with TODOs for every part. |
| `tsconfig.json`, `package.json` | TypeScript setup (strict mode on). Do not turn strict off. |
| `backend/main.py` | A small FastAPI with `GET /menu`, `POST /menu`, `DELETE /menu/{id}`. Run it as given. |
| `data/sample_search_response.json` | One real-shaped response, for reading and for offline testing. |

## Setup

1. Unzip the pack and open the folder in VS Code.
2. Install TypeScript: `npm install`
3. Compile: `npm run build` (or `npm run watch` while you work). This creates `dist/app.js`.
4. Serve the page. Do not double-click `index.html`, because modules and `fetch` need a web server:
   `python -m http.server 8080` (then open `http://localhost:8080`), or use VS Code Live Server.
5. Start the backend in a second terminal:
   `cd backend` then `pip install fastapi uvicorn` then `uvicorn main:app --reload`.
   Check `http://127.0.0.1:8000/docs`.

Try the public API in the browser first: `https://www.themealdb.com/api/json/v1/1/search.php?s=chicken`. Read the JSON before you write any code.

---

## The data (read this once)

- Search: `search.php?s=<name>`. Filter by category: `filter.php?c=<category>`. Category list: `list.php?c=list`.
- A search result has `strMeal`, `strCategory`, `strArea`, `strMealThumb`, `strInstructions`, plus `strIngredient1` to `strIngredient20` and `strMeasure1` to `strMeasure20`.
- Unused ingredient slots come back as empty strings, spaces, or `null`.
- If nothing matches, the API returns `{"meals": null}`, not an empty list.
- `filter.php` returns only the id, name and thumbnail of each meal.
- The test key `1` is shared and meant for learning. Do not send a request on every keystroke.

---

## Part 1: Page structure and styling (HTML and CSS)

Complete `index.html` and `styles.css`.

1. A header with the title, a search form (text input and a Search button) and a category dropdown. Use real `<label>`s and the ids named in the TODOs.
2. A results area that will hold a grid of cards, a status line, and a "My menu" panel.
3. Style it: CSS variables for colours, a responsive card grid (CSS Grid), a card with image, name, category and area, and a visible hover and focus state on buttons.
4. The page must stay usable when the window is narrowed to phone width (use a media query).

**Done when:** with the card HTML hard-coded once by hand, the page looks like a real menu page at both desktop and phone width.

## Part 2: Types (TypeScript)

In `src/app.ts`:

1. Finish the `MealsResponse` type. Remember `meals` can be `null`.
2. Write `toMeal(raw: ApiMeal): Meal`. It must loop through the 20 ingredient and measure slots, skip empty or whitespace-only ones, and return clean strings such as `"3 cloves garlic"`.
3. Test `toMeal` on `data/sample_search_response.json` (import it, or paste it in a scratch file). The sample has 3 real ingredients and 2 empty slots; your result must have exactly 3.

**Done when:** `npm run build` passes with zero errors in strict mode, and you did not use `any` anywhere.

## Part 3: Fetching data (GET)

1. `searchMeals(term)`: build the URL with `encodeURIComponent`, call `fetch`, check `response.ok`, parse JSON, return `Meal[]`, and return `[]` when `meals` is `null`.
2. `loadCategories()`: fill the dropdown when the page loads.
3. `mealsByCategory(category)`: call `filter.php`. Because that endpoint returns less data, decide how to fill the missing `Meal` fields (empty values, or a second lookup per meal). Write your decision and its trade-off in `ANSWERS.md`.
4. All three must be `async` functions with proper `try/catch` at the place where the user sees the result.

**Done when:** you can search "chicken" and "zzzz", and select a category, and each gives a sensible result.

## Part 4: Rendering and states

1. `renderMeals(meals)`: build one card per meal (image with `alt` text, name, category, area, a Save button, and a "Details" button).
2. `setStatus(message)`: show **Loading**, **No meals found**, and a readable **error** message. Never show raw error objects to the user.
3. Clear the previous results before rendering new ones.
4. A detail view for one meal (modal or expanded card): ingredient list and instructions.

**Done when:** loading, empty and error states each appear when they should. Test the error state by turning off your Wi-Fi, or by changing the URL on purpose.

## Part 5: Events and POST to your backend

1. `addEventListener` on the Search button (and the Enter key in the input). Read the input, trim it, ignore empty input, call `searchMeals`, then render.
2. Use **event delegation**: one listener on `#results` that handles clicks from all Save and Details buttons, using `data-` attributes to know which meal was clicked. Do not attach a listener to each card.
3. `saveToMenu(meal)`: `fetch` with `method: "POST"`, header `Content-Type: application/json`, and a `JSON.stringify` body that matches the `SavedMeal` model in `backend/main.py` (`meal_id`, `name`, `category`, `area`, `thumbnail`, `ingredients`).
4. Handle three outcomes differently, with a message the user can read:
   - **201**: saved. Add it to the "My menu" panel.
   - **409**: already on the menu.
   - **network failure** (backend not running): tell the user the menu server is not reachable.
5. When the page loads, call `GET /menu` and show what is already saved.

**Done when:** you save a dish, refresh the page, and it is still listed. Saving the same dish twice shows the "already saved" message. Stopping the backend shows the "not reachable" message.

## Part 6: Stretch (optional, strongest candidates only)

Pick any. None is required.

- Debounce the search so it waits until the user stops typing.
- A remove button on "My menu" that calls `DELETE /menu/{id}`.
- Cache search results in memory so the same search does not call the API twice.
- Move the backend's saved meals into your Week 2 layers (service, repository, PostgreSQL).
- Group the "My menu" panel by category.

## Part 7: ANSWERS.md

Write short answers (2 to 4 sentences each) in your own words:

1. Why does `{"meals": null}` need special handling, and what happens in your code if you forget it?
2. What is the difference between `interface ApiMeal` and `interface Meal`, and why keep both?
3. Why did the browser need CORS headers from your FastAPI, and where in `main.py` are they set?
4. What is event delegation, and what did it save you from writing?
5. Your decision for `filter.php` results (Part 3), and one trade-off of it.
6. One bug you hit, how you found it (console, Network tab, or compiler), and how you fixed it.

---

## What to submit

```
menu_explorer/
  index.html
  styles.css
  package.json  tsconfig.json
  src/app.ts
  backend/main.py
  README.md          how to run it, plus one screenshot of the page with results
  ANSWERS.md         Part 7
  .gitignore         must list node_modules/ and dist/
```

Do **not** include `node_modules/`. Include the compiled `dist/` only if you cannot run `npm run build` on a fresh machine.

## Checklist before you submit

- [ ] `npm run build` has zero errors, strict mode on, no `any`
- [ ] Search works for a real term, an empty term, and a term with no results
- [ ] Loading, empty and error states all appear correctly
- [ ] Category dropdown is filled from the API, not typed by hand
- [ ] One delegated click listener handles Save and Details
- [ ] POST sends a JSON body and the `Content-Type` header
- [ ] 201, 409 and network failure each show a different message
- [ ] Saved dishes survive a page refresh (loaded from `GET /menu`)
- [ ] Layout works at phone width
- [ ] `ANSWERS.md` is in your own words

## How this is reviewed

| Area | What a strong submission shows |
|---|---|
| Page and styling | Semantic HTML, labels, responsive grid, clear focus states |
| Types | Strict mode, no `any`, a clean `Meal` separated from the raw API shape |
| Data handling | `null` and empty slots handled, `response.ok` checked, URLs encoded |
| Events | One delegated listener, input validated, no duplicate requests |
| POST | Correct method, header, JSON body, and three distinct outcomes |
| Reflection | `ANSWERS.md` explains the why, not just the what |

## Tips

- Open the browser **Network** tab before you write code. Watch each request, its status and its response.
- Use `console.log` on the raw response once, then stop. Rely on types after that.
- If the POST fails with a CORS error in the console, the port your page runs on is not in `allow_origins` in `backend/main.py`. Add it.
- Commit after each part so you can go back.

*Data source: TheMealDB public API (test key). Public data only.*
