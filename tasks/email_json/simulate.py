"""Simulated users for the email task.

Builds emails from templates together with the answer a careful user would give.
These are always labelled "simulated". The held-out emails were written
separately and share no templates, names or order numbers with these.
"""

import json
import random
from datetime import date, timedelta

NAMES = [
    "Anna Berg", "Carlos Vega", "Mei Chen", "Jonas", "Aisha Bello", "Peter Novak", "Lucia",
    "Omar Farouk", "Chloe Martin", "Raj Patel", "Ingrid", "Samuel Osei", "Elena Rossi", "Kofi",
    "Hugo Lambert", "Dana White", "Yusuf", "Marta Silva", "Theo", "Rania Aziz",
]  # fmt: skip

REQUESTS = {
    "refund": [
        "The {item} broke on the first day and I want a refund.",
        "I sent the {item} back but have not been paid back yet.",
        "I am not happy with the {item}. Please refund me.",
    ],
    "delivery": [
        "My {item} has not arrived yet.",
        "Can you tell me where my {item} is?",
        "The tracking page for my {item} shows nothing.",
    ],
    "cancel": [
        "Please cancel my {item}.",
        "I do not want the {item} any more, so cancel the order.",
        "I made a mistake and need to cancel the {item}.",
    ],
    "change": [
        "Can you change the colour of my {item} to black?",
        "Please update the delivery address for my {item}.",
        "I would like a bigger size for the {item} I ordered.",
    ],
    "question": [
        "How do I clean the {item}?",
        "Does the {item} come with a guarantee?",
        "Is the {item} safe for children?",
    ],
}
ITEMS = ["backpack", "coffee machine", "keyboard", "tent", "sofa", "watch", "bicycle", "printer"]
DATE_FORMATS = ["%d %B %Y", "%B %d, %Y", "%Y-%m-%d", "%Y/%m/%d"]
DATE_PHRASES = ["I ordered it on {date}.", "This was on {date}.", "The order is from {date}."]
URGENT_PHRASES = ["This is urgent.", "I need an answer by tonight.", "Please hurry, it is urgent!"]
ORDER_PHRASES = ["Order {id}.", "My order number is {id}.", "Reference: {id}."]
GREETINGS = ["Hello,", "Hi,", "Dear support,", ""]
SIGN_OFFS = ["Thanks,", "Regards,", "Best,", ""]


def simulate(count: int, seed: int = 0) -> list[dict]:
    """Return `count` different emails, each with its correct answer."""
    rng = random.Random(seed)
    examples: dict[str, dict] = {}
    while len(examples) < count:
        request = rng.choice(list(REQUESTS))
        letters = "".join(rng.choices("ABCDEFGHJKLMNPRSTUVWXYZ", k=2))
        # Held-out order numbers never end in 00, so these can never match them.
        order_id = f"{letters}-{rng.randint(10, 99)}00" if rng.random() < 0.8 else None
        day = date(2025, 1, 1) + timedelta(rng.randrange(700)) if rng.random() < 0.6 else None
        name = rng.choice(NAMES) if rng.random() < 0.85 else None
        urgent = rng.random() < 0.3

        details = []
        if order_id:
            shown = rng.choice([order_id, order_id.lower(), f"#{order_id}", f"#{order_id.lower()}"])
            details.append(rng.choice(ORDER_PHRASES).format(id=shown))
        if day:
            shown = day.strftime(rng.choice(DATE_FORMATS))
            details.append(rng.choice(DATE_PHRASES).format(date=shown))
        if urgent:
            details.append(rng.choice(URGENT_PHRASES))
        rng.shuffle(details)

        sentence = rng.choice(REQUESTS[request]).format(item=rng.choice(ITEMS))
        ending = f"{rng.choice(SIGN_OFFS)} {name}".strip() if name else ""
        email = " ".join(
            part for part in [rng.choice(GREETINGS), sentence, *details, ending] if part
        )
        answer = {
            "name": name,
            "order_id": order_id,
            "request": request,
            "date": day.isoformat() if day else None,
            "urgent": urgent,
        }
        examples[email] = {
            "input": email,
            "answer": json.dumps(answer, ensure_ascii=False),
            "expected": answer,
        }
    return list(examples.values())
