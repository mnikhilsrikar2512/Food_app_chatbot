import os
import random
import requests
import time
import re
from bs4 import BeautifulSoup
from thefuzz import fuzz, process as fuzzy_process

# =================================================
# CONFIG
# =================================================

RESTAURANT_NAME = os.getenv("RESTAURANT_NAME", "FoodNyle")
RESTAURANT_SITE = os.getenv("RESTAURANT_SITE", "https://netapp.foodnyle.com").rstrip("/")

PAGES_TO_SCRAPE = {
    "home": f"{RESTAURANT_SITE}/",
    "about": f"{RESTAURANT_SITE}/About",
    "menu": f"{RESTAURANT_SITE}/Menu",
    "contact": f"{RESTAURANT_SITE}/Contact",
}

SCRAPE_TTL_SECONDS = 60 * 60  # 1 hour

# =================================================
# SMALL TALK & INTENTS
# =================================================

GREETINGS = [
    f"Hello! 👋 Welcome to {RESTAURANT_NAME}. How may I assist you today?",
    "Hi there! 😊 I'm here to help you explore our menu and services.",
    "Welcome! I can help you with our menu, locations, and more.",
]

NEGATIVES = ["bad", "late", "cold", "wrong", "angry", "upset", "terrible", "horrible"]

INTENTS = {
    "location": ["where are you", "address", "located", "location", "outlet", "branch"],
    "menu": ["menu", "food", "dishes", "eat", "serve", "items", "available"],
    "about": ["about", "who are you", "story", "history"],
    "contact": ["contact", "phone", "email", "reach", "call"],
    "hours": ["open", "close", "timing", "hours", "when"],
}

# =================================================
# GLOBAL STATE (CACHE)
# =================================================

SITE_KNOWLEDGE = {}
STRUCTURED_DATA = {
    "address": None,
    "phone": None,
    "hours": None,
}

SCRAPE_CACHE = {
    "last_refresh": 0
}

# =================================================
# SCRAPING
# =================================================

def scrape_page(url: str) -> str:
    try:
        res = requests.get(url, timeout=6)
        res.raise_for_status()

        soup = BeautifulSoup(res.text, "html.parser")
        for tag in soup(["script", "style", "noscript"]):
            tag.extract()

        return " ".join(soup.get_text().split())

    except Exception as e:
        print(f"[SCRAPE ERROR] {url}: {e}")
        return ""

# =================================================
# STRUCTURED DATA EXTRACTION
# =================================================

def extract_structured_data(text: str):
    # -------- PHONE (India-friendly) --------
    phone_match = re.search(r'(\+91[\s\-]?\d{10}|\b\d{10}\b)', text)
    if phone_match:
        STRUCTURED_DATA["phone"] = phone_match.group(1)

    # -------- HOURS --------
    hours_match = re.search(
        r'(\d{1,2}(:\d{2})?\s?(AM|PM).+?\d{1,2}(:\d{2})?\s?(AM|PM))',
        text,
        re.IGNORECASE
    )
    if hours_match:
        STRUCTURED_DATA["hours"] = hours_match.group(1)

    # -------- ADDRESS (INDIAN FORMAT) --------
    address_patterns = [
        r'([\w\s,.-]+,\s*(Hyderabad|Bengaluru|Bangalore|Chennai|Mumbai|Delhi|Pune|Kolkata)[\s,.-]*\d{6}?)',
        r'(Near\s+[\w\s,.-]+,\s*[\w\s,.-]+)',
        r'(Opp\s+[\w\s,.-]+,\s*[\w\s,.-]+)',
        r'([\w\s]+Store\s*\d+[\w\s,.-]+)',
    ]

    for pattern in address_patterns:
        match = re.search(pattern, text, re.IGNORECASE)
        if match:
            STRUCTURED_DATA["address"] = match.group(1).strip()
            break

# =================================================
# CACHE REFRESH
# =================================================

def refresh_site_knowledge_if_needed():
    now = time.time()

    if now - SCRAPE_CACHE["last_refresh"] < SCRAPE_TTL_SECONDS:
        return

    for key, url in PAGES_TO_SCRAPE.items():
        SITE_KNOWLEDGE[key] = scrape_page(url)

    SITE_KNOWLEDGE["location"] = SITE_KNOWLEDGE.get("contact", "")

    extract_structured_data(SITE_KNOWLEDGE["location"])
    extract_structured_data(SITE_KNOWLEDGE["home"])

    SCRAPE_CACHE["last_refresh"] = now

# =================================================
# CONTEXT PARSING (FROM .NET)
# =================================================

def parse_context(raw_message: str):
    """Splits user message and [CONTEXT] that .NET sends"""
    if "[CONTEXT]" in raw_message:
        # .NET appends its context last, so any earlier block was typed by the customer
        parts = raw_message.split("[CONTEXT]")
        return parts[0].strip(), parts[-1].strip()
    return raw_message.strip(), ""


def parse_products_from_context(context: str) -> list:
    """
    Parses product lines from context into structured dicts.
    Each line looks like:
      - DisplayName (Category: X) | Price: ₹180 | Veg: 1 | Active: 1 | ID: 45
    Returns list of dicts only where Active == 1
    """
    products = []
    for line in context.split("\n"):
        line = line.strip()
        if not line.startswith("-") or "Price:" not in line:
            continue

        try:
            # Remove leading dash
            line = line[1:].strip()

            # Split by |
            parts = [p.strip() for p in line.split("|")]

            # parts[0] = "DisplayName (Category: X)"
            name_cat = parts[0]
            name = name_cat.split("(")[0].strip()
            category = name_cat.split("Category:")[1].replace(")", "").strip() if "Category:" in name_cat else ""

            # parts[1] = "Price: ₹180"
            price_str = parts[1].replace("Price: ₹", "").strip()
            price = float(price_str)

            # parts[2] = "Veg: 1"  (1 = veg, 0 = non-veg)
            is_veg = parts[2].replace("Veg:", "").strip() == "1"

            # parts[3] = "Active: 1"  (1 = active, 0 = inactive)
            is_active = parts[3].replace("Active:", "").strip() == "1"

            # parts[4] = "ID: 45"
            product_id = int(parts[4].replace("ID:", "").strip())

            # Only include active products
            if not is_active:
                continue

            products.append({
                "name": name,
                "category": category,
                "price": price,
                "is_veg": is_veg,
                "product_id": product_id,
                "raw_line": line
            })

        except Exception as e:
            print(f"[PARSE ERROR] {line}: {e}")
            continue

    return products


def find_products(products: list, msg: str) -> list:
    """Returns the products whose name, or else category, shares the most words with msg"""
    def words(text):
        return {w.rstrip("s") for w in re.findall(r"\w+", text.lower())}

    asked = words(msg) - {"veg", "non", "nonveg", "vegetarian"}
    for field in ("name", "category"):
        scores = [len(asked & words(p[field])) for p in products]
        best = max(scores, default=0)
        if best:
            return [p for p, score in zip(products, scores) if score == best]
    return []


def price_limits(msg: str):
    """Reads limits such as "under 200" or "above rs 100". Returns (lowest, highest, msg without them)"""
    limits = {"low": 0, "high": float("inf")}
    for key, words in (("high", "under|below|less than|within|up ?to|max(?:imum)?"), ("low", "above|over|more than|at least")):
        # The last part skips times and distances, such as "within 30 minutes"
        found = re.search(rf"\b(?:{words})\s*(?:₹|rs\.?|inr)?\s*(\d{{2,5}})\b(?!\s*(?:min|hour|hr|km|day|people|am\b|pm\b|%))", msg)
        if found:
            limits[key] = int(found.group(1))
            msg = msg.replace(found.group(0), " ")
    return limits["low"], limits["high"], msg


def answer_by_price(msg: str, products: list) -> str | None:
    """Answers questions such as "veg starters under 200"."""
    low, high, rest = price_limits(msg)
    if low == 0 and high == float("inf"):
        return None
    named = find_products(products, rest) or products
    items = [p for p in named if low <= p["price"] <= high]
    if re.search(r"\bnon[\s-]?veg", rest):
        items = [p for p in items if not p["is_veg"]]
    elif re.search(r"\bveg", rest):
        items = [p for p in items if p["is_veg"]]
    if not items:
        return "Sorry, nothing on our menu matches that price. Try a different amount!"
    items.sort(key=lambda p: p["price"])
    result = format_product_list_header("search", len(items)) + "\n\n" + "\n".join(format_product(p) for p in items[:8])
    if len(items) > 8:
        result += f"\n\n📝 Showing 8 of {len(items)} items."
    return result


def is_complaint(msg: str, context: str) -> bool:
    """Checks for negative words, ignoring those in names like Cold Coffee"""
    msg = re.sub(r"\bcold (drink|beverage|coffee)", " ", msg)
    for p in parse_products_from_context(context):
        for name in (p["name"], p["category"]):
            if name:
                msg = msg.replace(name.lower(), " ")
    return any(word in NEGATIVES for word in re.findall(r"\w+", msg))


def format_product(p: dict) -> str:
    """Formats a single product professionally with ADD button marker.
       Token: [ADD:productId:price:vegFlag]   vegFlag → 1 = veg, 0 = non-veg
    """
    veg_flag = 1 if p["is_veg"] else 0
    return f"{p['name']} - ₹{p['price']:.0f} [ADD:{p['product_id']}:{p['price']}:{veg_flag}]"


def format_product_list_header(category_type: str, count: int) -> str:
    """Creates a professional header for product lists"""
    headers = {
        "veg": f"🥬 VEGETARIAN OPTIONS ({count} items available)",
        "non-veg": f"🍗 NON-VEGETARIAN OPTIONS ({count} items available)",
        "cheap": f"💰 MOST AFFORDABLE ITEMS (Budget-Friendly)",
        "expensive": f"💎 PREMIUM SELECTION (Top-tier Quality)",
        "all": f"🍽️ COMPLETE MENU ({count} items)",
        "search": f"🔍 SEARCH RESULTS ({count} items found)"
    }
    return headers.get(category_type, f"📋 ITEMS ({count} available)")


def answer_from_context(msg: str, context: str) -> str | None:
    """If context has data, try to answer directly from it with professional formatting"""
    if not context:
        return None

    # Parse all active products from context
    all_products = parse_products_from_context(context)

    # ---- User gives a price limit
    by_price = answer_by_price(msg, all_products) if all_products else None
    if by_price:
        return by_price

    # ---- User asks about categories / menu
    if any(w in msg for w in ["categor", "what do you have", "menu", "sections", "what do you serve"]):
        for line in context.split("\n"):
            if line.startswith("Categories:"):
                cats = line.replace("Categories:", "").strip()
                return f"📋 OUR MENU CATEGORIES\n\nWe offer: {cats}\n\nAsk me about any category to see items!"
        return None

    # ---- User asks about location / address / outlet
    if any(w in msg for w in ["location", "address", "where", "outlet", "branch"]):
        outlet_lines = []
        capture = False
        for line in context.split("\n"):
            if line.startswith("Outlets:"):
                capture = True
                continue
            if capture:
                if not line.strip().startswith("-") or "Price:" in line:
                    break
                outlet_lines.append(line.strip())
        if outlet_lines:
            formatted_outlets = "\n\n".join(outlet_lines)
            return f"📍 OUR LOCATIONS\n\n{formatted_outlets}\n\nVisit us at any of these locations!"
        return None

    # ---- User asks about veg items only
    if any(w in msg for w in ["veg", "vegetarian"]):
        # Make sure we don't match "non veg" here
        if not any(w in msg for w in ["non veg", "nonveg", "non-veg"]):
            veg_items = [p for p in all_products if p["is_veg"]]
            veg_items = find_products(veg_items, msg) or veg_items
            if veg_items:
                count = len(veg_items)
                header = format_product_list_header("veg", count)
                # Limit to 8 items for readability
                items_to_show = veg_items[:8]
                lines = [format_product(p) for p in items_to_show]
                result = f"{header}\n\n" + "\n".join(lines)
                if count > 8:
                    result += f"\n\n📝 Showing {len(items_to_show)} of {count} items. Ask for specific items to see more!"
                return result
            return "We currently don't have vegetarian items available. Please check back later!"

    # ---- User asks about non-veg items
    if any(w in msg for w in ["non veg", "nonveg", "non-veg"]):
        non_veg_items = [p for p in all_products if not p["is_veg"]]
        non_veg_items = find_products(non_veg_items, msg) or non_veg_items
        if non_veg_items:
            count = len(non_veg_items)
            header = format_product_list_header("non-veg", count)
            items_to_show = non_veg_items[:8]
            lines = [format_product(p) for p in items_to_show]
            result = f"{header}\n\n" + "\n".join(lines)
            if count > 8:
                result += f"\n\n📝 Showing {len(items_to_show)} of {count} items."
            return result
        return "We currently don't have non-vegetarian items available."

    # ---- Specific non-veg keywords (chicken, biryani, mutton, meat)
    if any(w in msg for w in ["chicken", "mutton", "biryani", "meat", "fish", "egg"]):
        matched = find_products(all_products, msg)
        if matched:
            count = len(matched)
            header = format_product_list_header("search", count)
            items_to_show = matched[:8]
            lines = [format_product(p) for p in items_to_show]
            return f"{header}\n\n" + "\n".join(lines)
        return "Sorry, we couldn't find matching items. Try browsing our full menu!"

    # ---- User asks about price / cheap / expensive
    if any(w in msg for w in ["price", "cheap", "affordable", "expensive", "costly", "cost", "budget"]):
        if all_products:
            named = find_products(all_products, msg)
            sorted_products = sorted(named or all_products, key=lambda p: p["price"])

            if "cheap" in msg or "affordable" in msg or "budget" in msg:
                header = format_product_list_header("cheap", 5)
                items = sorted_products[:5]
                lines = [format_product(p) for p in items]
                return f"{header}\n\n" + "\n".join(lines) + "\n\n💡 Great value for money!"
            
            elif "expensive" in msg or "costly" in msg or "premium" in msg:
                sorted_products.reverse()
                header = format_product_list_header("expensive", 5)
                items = sorted_products[:5]
                lines = [format_product(p) for p in items]
                return f"{header}\n\n" + "\n".join(lines) + "\n\n✨ Experience the best!"
            
            else:
                count = len(sorted_products)
                header = format_product_list_header("search" if named else "all", count)
                items = sorted_products[:8]
                lines = [format_product(p) for p in items]
                result = f"{header}\n\n" + "\n".join(lines)
                if count > 8:
                    result += f"\n\n📝 Showing {len(items)} of {count} items."
                return result
        return None

    # ---- General food name search (last product check)
    msg_words = [w.lower() for w in msg.split() if len(w) > 2]
    if msg_words:
        matched = find_products(all_products, msg) or [p for p in all_products if any(w in p["name"].lower() for w in msg_words)]
        if matched:
            count = len(matched)
            header = format_product_list_header("search", count)
            items = matched[:5]
            lines = [format_product(p) for p in items]
            result = f"{header}\n\n" + "\n".join(lines)
            if count > 5:
                result += f"\n\n📝 Showing {len(items)} of {count} matching items."
            return result

    return None  # couldn't answer from context, let normal flow handle

# =================================================
# HELPERS
# =================================================

def detect_intent(msg: str) -> str | None:
    for intent, phrases in INTENTS.items():
        # Match from the start of a word, so "great" is not "eat" but "timings" is "timing"
        if any(re.search(rf"\b{re.escape(p)}", msg) for p in phrases):
            return intent
    return None


def extract_relevant_snippet(text: str, msg: str) -> str:
    msg_words = [w for w in msg.split() if len(w) > 3]
    sentences = text.split(". ")

    scored = []
    for sentence in sentences:
        score = sum(1 for w in msg_words if w in sentence.lower())
        if score > 0:
            scored.append((score, sentence))

    if scored:
        scored.sort(reverse=True, key=lambda x: x[0])
        return scored[0][1][:300] + "."

    return text[:250] + "..."

# =================================================
# MAIN CHAT HANDLER
# =================================================

def process_message(message: str) -> str:
    # Split context from message (.NET sends context)
    raw_msg, context = parse_context(message)
    msg = raw_msg.lower().strip(" \t\n!?.,")

    # Ensure scraped data is fresh
    refresh_site_knowledge_if_needed()

    # Intent detection first
    intent = detect_intent(msg)

    # ---- Small talk (only if no intent) ----
    if msg in {"hi", "hello", "hey", "hello there", "hi there"} and not intent:
        return random.choice(GREETINGS)

    if "how are you" in msg or "how r u" in msg:
        return "I'm doing great! Thank you for asking. 😊\n\nHow may I assist you today?"

    if msg in {"thanks", "thank you", "thank u", "tq"}:
        return "You're very welcome! 🙏\n\nIs there anything else I can help you with?"

    if msg in {"bye", "goodbye", "see you", "cya"}:
        return f"Goodbye! 👋\n\nThank you for choosing {RESTAURANT_NAME}. We look forward to serving you again soon!"

    # ---- Negative sentiment ----
    if is_complaint(msg, context):
        return (
            "I'm truly sorry to hear about your experience. 😔\n\n"
            "Your feedback is important to us. Would you like me to connect you with our support team? "
            "They'll be happy to assist you and make things right."
        )

    # ---- Try answering from .NET context first (dynamic data) ----
    context_answer = answer_from_context(msg, context)
    if context_answer:
        return context_answer

    # ---- Structured answers from scraped data ----
    if intent == "location" and STRUCTURED_DATA["address"]:
        return (
            f"📍 LOCATION\n\n"
            f"You can find us at:\n{STRUCTURED_DATA['address']}\n\n"
            f"We'd love to see you there!"
        )

    if intent == "contact" and STRUCTURED_DATA["phone"]:
        return (
            f"📞 CONTACT US\n\n"
            f"Phone: {STRUCTURED_DATA['phone']}\n\n"
            f"Feel free to call us anytime during business hours!"
        )

    if intent == "hours" and STRUCTURED_DATA["hours"]:
        return (
            f"🕒 BUSINESS HOURS\n\n"
            f"We're open: {STRUCTURED_DATA['hours']}\n\n"
            f"Visit us anytime during these hours!"
        )

    # ---- Intent-based snippet from scraped pages ----
    if intent and intent in SITE_KNOWLEDGE:
        page_text = SITE_KNOWLEDGE[intent]
        if page_text:
            snippet = extract_relevant_snippet(page_text, msg)
            return f"ℹ️ INFORMATION\n\n{snippet}"

    # ---- Fuzzy fallback (last resort) ----
    pages = [key for key, text in SITE_KNOWLEDGE.items() if text]
    for word in re.findall(r"\w+", msg):
        match = fuzzy_process.extractOne(word, pages, scorer=fuzz.ratio, score_cutoff=80)
        if match:
            key_match = match[0]
            return f"ℹ️ Here's what I found:\n\n{SITE_KNOWLEDGE[key_match][:300]}..."

    # ---- Final fallback ----
    return (
        "I'm here to help! 😊\n\n"
        "I can assist you with:\n"
        "• 🍽️ Menu & Food Items\n"
        "• 📍 Location & Outlets\n"
        "• 🕒 Business Hours\n"
        "• 📞 Contact Information\n\n"
        "Try asking: \"Show me the menu\" or \"Where are you located?\""
    )