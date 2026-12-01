# AI Shopping Agent

LangChain agent (gpt-oss-120b on GroqCloud) that searches a SQLite product catalog and places orders, with a Streamlit chat UI.

## Setup

```bash
cp .env.example .env   # then put your GROQ_API_KEY in .env
uv sync
uv run python -m src.database   # optional: creates + seeds data/shop.db (the app also does this)
uv run streamlit run app.py
```

## Layout

- `src/database.py` – SQLite schema (`products`, `orders`), seed catalog, query helpers
- `src/agent.py` – LangChain `create_agent` with tools: `search_products`, `get_product_details`, `place_order`, `get_recent_orders`
- `app.py` – Streamlit UI (sidebar: New chat, sample questions, recent orders)

Placing an order only inserts a row into the `orders` table (prototype).

## Run with Docker

```bash
docker compose up -d --build    # builds the image and starts http://localhost:8501
docker compose logs -f          # follow logs
docker compose down             # stop (orders persist in the shop-data volume)
```

`GROQ_API_KEY` is read from `.env` at runtime via `env_file`; it is not copied into the image.
