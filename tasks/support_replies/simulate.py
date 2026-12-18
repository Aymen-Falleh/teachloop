"""Simulated customers for the support task, with replies in the shop's style.

Always labelled "simulated". The held-out messages were written separately.
"""

import random

from tasks.support_replies.scoring import SIGN_OFF

NAMES = ["Anna", "Carlos", "Mei", "Jonas", "Aisha", "Peter", "Lucia", "Omar", "Chloe", "Raj"]
ITEMS = ["bookcase", "dining table", "armchair", "bed frame", "wardrobe", "side table", "bench"]

# (message, reply, whether it is about an order)
SITUATIONS = [
    (
        "My {item} arrived with a deep scratch.",
        "I'm sorry your {item} arrived scratched. Could you send us a photo of the damage? "
        "The team will check it and tell you what we can do next.",
        True,
    ),
    (
        "My {item} still has not come and nobody tells me anything.",
        "Thank you for telling us, and I'm sorry you had to ask. The team will check where your "
        "{item} is and write back with what they find.",
        True,
    ),
    (
        "I want my money back for the {item}.",
        "Thank you for your message about the {item}. The team will check your order and explain "
        "the options. Could you tell us what went wrong with it?",
        True,
    ),
    (
        "A bag of screws is missing from the {item} box.",
        "I'm sorry the screws for your {item} were missing. The team will check which bag you "
        "need. Could you tell us the step you are on in the manual?",
        True,
    ),
    (
        "Please cancel the {item} I ordered.",
        "Thank you for letting us know. The team will check whether your {item} has left the "
        "warehouse and confirm if we can still cancel it.",
        True,
    ),
    (
        "How should I clean the {item}?",
        "Thank you for asking. A soft, slightly damp cloth is best for the {item}. Dry it "
        "straight after, and keep it away from strong cleaning products.",
        False,
    ),
    (
        "Do you sell the {item} in a darker wood?",
        "Thank you for your interest in the {item}. The team will check which finishes are "
        "available. Is there a particular shade you have in mind?",
        False,
    ),
]
OPENINGS = ["Hello. ", "Hi, ", "Good morning. ", ""]
EXTRAS = ["", " I have been a customer for years.", " Please answer soon.", " This is annoying."]


def simulate(count: int, seed: int = 0) -> list[dict]:
    rng = random.Random(seed)
    examples: dict[str, dict] = {}
    while len(examples) < count:
        message, reply, about_order = rng.choice(SITUATIONS)
        item = rng.choice(ITEMS)
        name = rng.choice(NAMES) if rng.random() < 0.8 else None
        # Held-out order numbers use five digits, so these can never match them.
        order = f"{rng.randint(1000, 9999)}" if about_order and rng.random() < 0.5 else None
        ask_order = about_order and order is None

        text = rng.choice(OPENINGS) + message.format(item=item)
        text += f" Order {order}." if order else ""
        text += rng.choice(EXTRAS) + (f" {name}" if name else "")
        body = reply.format(item=item)
        if ask_order:
            body += " What is your order number?"
        examples[text] = {
            "input": text,
            "answer": f"Hi {name or 'there'},\n\n{body}\n\n{SIGN_OFF}",
            "expected": {"name": name, "ask_order": ask_order},
        }
    return list(examples.values())
