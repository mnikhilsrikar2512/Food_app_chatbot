# Food App Chatbot

A chatbot API for restaurants. It answers questions about the menu, prices, outlets, opening hours and contact details, and returns an "add to order" marker for each dish. It works by rules and word matching, so it needs no AI model and costs nothing per message.

![A request for veg starters under 200 rupees, and the reply with two matching dishes](screenshot.png)

*A customer's question with the menu, and the reply, in the built-in API docs (shortened).*

## Features

- **Menu search:** by dish, category, veg or non-veg, cheapest or most expensive
- **Price limits:** "veg starters under 200" or "biryani above 150 and below 300"
- **Any restaurant:** set its name and website, and run one copy for each
- **Live menu:** your ordering app sends the current menu with each message, so prices are never out of date
- **Website details:** reads opening hours, phone and address from the restaurant's website, and refreshes them every hour
- **Complaints:** recognises unhappy customers and replies with an apology
- **Access keys:** one for each customer

It does not take payments or place orders itself. Your ordering app does that, and should look up the price by product ID instead of trusting the price in the chat.

## Setup

You need Python 3.10 or newer.

```bash
git clone https://github.com/mnikhilsrikar2512/Food_app_chatbot.git
cd Food_app_chatbot
python -m venv venv
source venv/bin/activate      # Windows: venv\Scripts\activate
pip install -r requirements.txt
RESTAURANT_NAME="Spice Hub" RESTAURANT_SITE="https://spicehub.example" uvicorn main:app
```

The API runs at `http://localhost:8000`, with docs at `/docs`.

| Variable | What it does | Default |
|---|---|---|
| `RESTAURANT_NAME` | The name used in replies | `FoodNyle` |
| `RESTAURANT_SITE` | The website to read. It needs the pages `/About`, `/Menu` and `/Contact` | `https://netapp.foodnyle.com` (not live) |
| `API_KEYS` | One key for each customer | not set |

## API

### `POST /chat`

Send the customer's words, then `[CONTEXT]` and the current menu:

```json
{
  "message": "veg items under 150\n[CONTEXT]\nCategories: Drinks, Biryani\nOutlets:\n- Main Street, Hyderabad\nProducts:\n- Cold Coffee (Category: Drinks) | Price: ₹90 | Veg: 1 | Active: 1 | ID: 2\n- Chicken Biryani (Category: Biryani) | Price: ₹250 | Veg: 0 | Active: 1 | ID: 4"
}
```

```json
{
  "reply": "🔍 SEARCH RESULTS (1 items found)\n\nCold Coffee - ₹90 [ADD:2:90.0:1]"
}
```

- Turn each `[ADD:id:price:veg]` into an "Add" button. `veg` is `1` for veg and `0` for non-veg.
- Products with `Active: 0` are never offered.
- Without `[CONTEXT]`, the bot can only answer from the website.
- A message can be up to 100,000 characters, including the menu.

### `GET /health`

Returns `{"status": "ok"}`, and needs no key.

## Access keys

Set `API_KEYS` to give each customer their own key. Requests must then send it in the `X-API-Key` header, and removing a key ends that customer's access after a restart. Without `API_KEYS` the API is open, so only run it that way on your own computer.

```bash
python -c "import secrets; print(secrets.token_urlsafe(32))"   # makes a key
API_KEYS="acme:KEY1,beta:KEY2" uvicorn main:app
```

Call `/chat` from the restaurant's own server. A key placed in a web page can be read by any visitor.

## Before you go live

- Set `API_KEYS`, and run the API behind HTTPS.
- Replace `allow_origins=["*"]` in `main.py` with your own website.
- Add rate limiting, which is not built in.

## Files

| File | Purpose |
|---|---|
| `main.py` | The API |
| `chatbot_logic.py` | Understands messages and writes replies |
| `auth.py` | Access keys |
| `test_chatbot.py`, `test_end_to_end.py` | Tests, with a stand-in website and menu |
| `models.py`, `restaurant_info.txt` | From an earlier version, not used |

## Tests

```bash
pip install pytest httpx
python -m pytest
```
