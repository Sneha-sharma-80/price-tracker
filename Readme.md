# Price Tracker

A lightweight **Price Tracker** demo built with **Flask**, **SQLite**, and plain JavaScript + Bootstrap. It lets you add product URLs with target prices, fetch current prices (demo uses HTML parsing with a fallback to simulated random prices), store price history, and send email alerts when a product hits its target price.

---

## Demo / Screenshot

> Replace these placeholders with actual screenshots after you run the app:

* `screenshots/overview.png` — App main UI
* `screenshots/track-result.png` — Track / results panel

---

## Features

* Add products (URL + target price) and store them in SQLite
* Fetch current prices using HTML parsing (BeautifulSoup) with robust request retries
* Demo fallback uses randomized prices when scraping fails
* Scheduled background fetch (APScheduler) to update prices and trigger alerts
* Price history persisted to `price_history` table
* Export tracked products to CSV
* Simple in-memory quick-track for demo usage

---

## Tech stack

* Python 3.8+
* Flask
* SQLite
* requests + urllib3 retry
* BeautifulSoup (bs4)
* APScheduler (background job)
* Bootstrap 5 (frontend)
* Chart.js (price chart)

---

## Repository structure (important files)

```
├── app.py                 # Flask app, routes, scheduler
├── tracked.db             # SQLite DB (created automatically)
├── requirements.txt       # (create from pip freeze)
├── templates/
│   └── index.html         # Frontend UI
├── static/
│   ├── css/style.css
│   └── js/main.js
└── README.md
```

---

## Prerequisites

* Python 3.8 or newer
* Git (optional, for cloning)

---

## Quick start (local)

1. Clone the repo

```bash
git clone <your-repo-url>
cd <repo-folder>
```

2. Create virtualenv & install deps

```bash
python -m venv venv
source venv/bin/activate        # macOS / Linux
venv\Scripts\activate         # Windows
pip install -r requirements.txt
```

> If `requirements.txt` is not present, generate it with:

```bash
pip install flask requests beautifulsoup4 apscheduler python-dotenv
pip freeze > requirements.txt
```

3. Create a `.env` file in the project root (optional but recommended)

```
# .env example
DATABASE=tracked.db
SECRET_KEY=replace-with-a-secret
FETCH_INTERVAL_MINUTES=30
# Optional SMTP (for alerts)
SMTP_HOST=smtp.gmail.com
SMTP_PORT=587
SMTP_USER=your@email.com
SMTP_PASS=yourpassword
ALERT_FROM=your@email.com
ALERT_TO=target@email.com
```

4. Run the app

```bash
python app.py
```

Open `http://127.0.0.1:5000/` in your browser.

**Important:** The Flask app is run with `use_reloader=False` in `app.py` so the scheduler job is not started twice when running locally.

---

## Environment variables (summary)

* `DATABASE` — path to SQLite DB (default: `tracked.db`)
* `SECRET_KEY` — Flask secret key (default: `dev-secret`)
* `FETCH_INTERVAL_MINUTES` — scheduler interval in minutes (default: 30)
* `SMTP_HOST`, `SMTP_PORT`, `SMTP_USER`, `SMTP_PASS`, `ALERT_FROM`, `ALERT_TO` — optional SMTP settings for email alerts

---

## API Endpoints

> All endpoints assume the app runs at `/`.

### `GET /` — UI

Renders `index.html` frontend.

### `GET /api/products` — list products

Returns JSON array of tracked products.

### `POST /api/products` — add product to DB

JSON body: `{ "url": "https://...", "target_price": 123.45, "title": "Optional title" }`

### `DELETE /api/products?id=<id>` — remove product

Deletes the product with the given `id`.

### `POST /api/fetch` — manual fetch

Triggers a fetch of current prices for all DB products. Returns `{ updated: <n>, alerts: <m> }`.

### `GET /track` — in-memory quick-track

Reads `tracked_products` (in-memory list added via `/add`) and returns current prices for them (demo).

### `POST /add` — add to in-memory tracked list

Accepts JSON `{ url: ..., target_price: ... }` for quick demo tracking (not persisted).

### `GET /api/export` — export CSV

Returns a CSV file with tracked products and last checked prices.

---

## How price scraping works (short)

* `fetch_price_from_html` uses a `requests.Session()` with retry adapters and attempts to find price-like elements using common selectors (Amazon selectors, generic `.price`, `meta[itemprop=price]`, etc.).
* If parsing fails or selector not found, the demo fallback `fetch_price_demo` (random price) is used so demo flows continue.

---

## Scheduler & alerts

* `APScheduler` is configured to run `scheduled_fetch` periodically (interval from `FETCH_INTERVAL_MINUTES`).
* Each run updates `products.current_price` and inserts a row into `price_history`.
* If a product's price ≤ target price, an alert is queued; if SMTP credentials are set, `send_alert` sends an email.
* In the absence of SMTP credentials, `send_alert` prints the alert to console (safe fallback).

---

## Development notes & suggestions

* Improve the scraping selectors per target websites (Amazon, Flipkart, etc.)
* Add user authentication if you want multi-user tracking
* Add pagination + filtering for `price_history` table
* Add unit tests for scraping helpers and API endpoints
* Consider Dockerizing the app for consistent deployment

---

## Common commands & cURL examples

Get all products:

```bash
curl http://127.0.0.1:5000/api/products
```

Add product (DB):

```bash
curl -X POST http://127.0.0.1:5000/api/products \
  -H 'Content-Type: application/json' \
  -d '{"url":"https://example.com/p/1","target_price":499}'
```

Trigger fetch (manual):

```bash
curl -X POST http://127.0.0.1:5000/api/fetch
```

Export CSV in browser: open `http://127.0.0.1:5000/api/export` or visit the Export button in the UI.

---

## Contribution

If you want to add features or fixes:

1. Fork the repo
2. Create a branch `feature/your-feature`
3. Make small, focused commits
4. Open a PR with a clear description

Suggested quick-win PRs to improve your GitHub activity:

* Add screenshots and demo GIFs
* Add a `docs/` folder with architecture diagram
* Add unit tests and a `CI` workflow
* Implement Dockerfile & docker-compose

---

## License

Choose a license (for example MIT). Example short MIT header:

```
MIT License

Copyright (c) <year> <your-name>

Permission is hereby granted, free of charge, to any person obtaining a copy
... (standard MIT text)
```

---

If you want, I can also:

* Generate `requirements.txt` for you
* Create a `Dockerfile` and `docker-compose.yml`
* Add a short `CONTRIBUTING.md` and `CODE_OF_CONDUCT.md`

Tell me which of these you want next and I will add them.
