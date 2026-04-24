import json
import os

SEEN_FILE = "seen_orders.json"


def load_seen() -> set:
    if not os.path.exists(SEEN_FILE):
        return set()
    with open(SEEN_FILE, "r") as f:
        return set(json.load(f))


def save_seen(seen: set):
    with open(SEEN_FILE, "w") as f:
        json.dump(list(seen), f)


def mark_seen(order_id: str):
    seen = load_seen()
    seen.add(order_id)
    save_seen(seen)


def is_seen(order_id: str) -> bool:
    return order_id in load_seen()
