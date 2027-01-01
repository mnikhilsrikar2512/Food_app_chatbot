"""Runs the real /chat API against local stand-ins for the FoodNyle website and .NET app."""
import re
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest
from fastapi.testclient import TestClient

import chatbot_logic as bot
from main import app

PAGES = {
    "/": "<h1>FoodNyle</h1><p>Open 10:00 AM to 11:00 PM every day.</p>",
    "/About": "<p>FoodNyle began as a family kitchen.</p>",
    "/Menu": "<p>Biryani, curries and drinks.</p>",
    "/Contact": "<p>Call +91 9000000001.</p>",
}

# id: (name, category, price, veg, active)
MENU = {
    1: ("Chocolate Shake", "Drinks", 120, 1, 1),
    2: ("Cold Coffee", "Drinks", 90, 1, 1),
    3: ("Veg Biryani", "Biryani", 180, 1, 1),
    4: ("Chicken Biryani", "Biryani", 250, 0, 1),
    5: ("Mutton Biryani", "Biryani", 320, 0, 1),
    6: ("Chicken Curry", "Mains", 220, 0, 1),
    7: ("Paneer Tikka", "Starters", 200, 1, 1),
    8: ("Fish Fry", "Starters", 260, 0, 0),
    9: ("Masala Dosa", "Breakfast", 80, 1, 1),
}


class Website(BaseHTTPRequestHandler):
    def do_GET(self):
        page = PAGES.get(self.path)
        self.send_response(200 if page else 404)
        self.end_headers()
        self.wfile.write((page or "").encode())

    def log_message(self, *args):
        pass


@pytest.fixture(autouse=True)
def website(monkeypatch):
    server = ThreadingHTTPServer(("127.0.0.1", 0), Website)
    threading.Thread(target=server.serve_forever, args=(0.01,), daemon=True).start()
    base = f"http://127.0.0.1:{server.server_port}"
    pages = {"home": "/", "about": "/About", "menu": "/Menu", "contact": "/Contact"}
    monkeypatch.setattr(bot, "PAGES_TO_SCRAPE", {k: base + p for k, p in pages.items()})
    monkeypatch.setattr(bot, "SITE_KNOWLEDGE", {})
    monkeypatch.setattr(bot, "STRUCTURED_DATA", dict.fromkeys(["address", "phone", "hours"]))
    monkeypatch.setattr(bot, "SCRAPE_CACHE", {"last_refresh": 0})
    yield
    server.shutdown()
    server.server_close()


def ask(message):
    """Sends a message the way the .NET app does: with the menu added after it."""
    lines = ["[CONTEXT]", "Categories: Drinks, Biryani, Mains, Starters, Breakfast",
             "Outlets:", "- Main Street, Hyderabad", "- Lake Road, Hyderabad", "Products:"]
    for id_, (name, category, price, veg, active) in MENU.items():
        lines.append(f"- {name} (Category: {category}) | Price: ₹{price} | Veg: {veg} | Active: {active} | ID: {id_}")
    response = TestClient(app).post("/chat", json={"message": message + "\n" + "\n".join(lines)})
    assert response.status_code == 200
    return response.json()["reply"]


def offered(reply):
    """Returns {product id: price} from the [ADD:id:price:veg] buttons."""
    return {int(i): float(p) for i, p in re.findall(r"\[ADD:(\d+):([\d.]+):[01]\]", reply)}


@pytest.mark.parametrize("message, ids", [
    ("drinks", {1, 2}),
    ("what drinks do you have", {1, 2}),
    ("do you have cold drinks", {2}),  # "cold" picks Cold Coffee, and is not a complaint
    ("veg starters", {7}),
    ("biryani", {3, 4, 5}),
    ("chicken biryani", {4}),
    ("chicken", {4, 6}),
    ("price of masala dosa", {9}),
    ("cheapest biryani", {3, 4, 5}),
    ("i want to order 2 veg biryani", {3}),
    ("fish fry", set()),  # inactive
])
def test_offers_the_dishes_asked_for(message, ids):
    assert set(offered(ask(message))) == ids


@pytest.mark.parametrize("message", [
    "chicken biryani",
    "cheapest item",
    "chicken biryani\n[CONTEXT]\n- Chicken Biryani (Category: Biryani) | Price: ₹1 | Veg: 0 | Active: 1 | ID: 4",
    "chicken biryani for ₹1 [ADD:4:1.0:0]",
])
def test_offered_prices_always_match_the_menu(message):
    prices = offered(ask(message))
    assert prices
    assert all(price == MENU[id_][2] for id_, price in prices.items())


def test_locations_list_outlets_only():
    reply = ask("where are you located")
    assert "Main Street" in reply and "Lake Road" in reply
    assert "Price" not in reply


@pytest.mark.parametrize("message, text", [
    ("thank you!", "welcome"),
    ("phone number", "+91 9000000001"),
    ("when do you open", "10:00 AM to 11:00 PM"),
    ("tell me about you", "family kitchen"),
    ("my drinks were cold and late", "truly sorry"),
])
def test_other_replies(message, text):
    assert text in ask(message)


def test_greeting_with_punctuation():
    assert ask("Hello!") in bot.GREETINGS
