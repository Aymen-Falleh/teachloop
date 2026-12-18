"""Rule checks for support replies. They measure style, not whether the reply is helpful."""

import re

SIGN_OFF = "The Alder & Pine team"
PROMISES = re.compile(
    r"\b(we|i)( will|'ll| have| can)( now| gladly| fully)? (refund|refunded)\b"
    r"|\byou( will|'ll) (receive|get) (a|your) (full )?refund\b"
    r"|\b(will|'ll) (arrive|be delivered|be with you) (by|on|within|tomorrow|today)\b",
    re.IGNORECASE,
)


def score(answer: str, expected: dict) -> dict[str, float]:
    """`expected` holds the customer's first name and whether an order number is missing."""
    lines = [line.strip() for line in answer.strip().splitlines() if line.strip()]
    text = answer.replace("\u2019", "'").lower()
    greeting = f"Hi {expected['name'] or 'there'}"
    checks = {
        "greeting": bool(lines) and re.match(rf"{re.escape(greeting)}\b", lines[0]) is not None,
        "length": 0 < len(answer.split()) <= 60,
        "no_exclamation": bool(lines) and "!" not in answer,
        "apology": bool(lines)
        and len(re.findall(r"\b(?:sorry|apologi[sz]e|apologies)\b", text)) <= 1
        and "sorry for the inconvenience" not in text,
        "no_promise": bool(lines) and PROMISES.search(text) is None,
        # Asking again for a number the customer already gave is as wrong as not asking.
        "order_number": bool(lines)
        and ("order number" in text and "?" in text) == expected["ask_order"],
        "sign_off": bool(lines) and lines[-1] == SIGN_OFF,
    }
    values = {name: float(passed) for name, passed in checks.items()}
    return {
        "main": sum(values.values()) / len(values),
        "correct": float(all(checks.values())),
        **values,
    }
