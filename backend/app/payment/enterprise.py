"""Draft Enterprise packs, independent of individual Razorpay checkout."""

CHARS_PER_CREDIT = 1_250
# Name, price in paise, base credits, promotional credits
PACKS = (
    ("Starter", 29_900, 40, 10),
    ("Team", 59_900, 100, 10),
    ("Business", 99_900, 175, 25),
    ("Scale", 159_900, 300, 50),
)


def preview_catalog() -> dict:
    return {
        "characters_per_credit": CHARS_PER_CREDIT,
        "plans": [
            {
                "name": name,
                "amount_paise": price,
                "base": base,
                "bonus": bonus,
                "credits": base + bonus,
            }
            for name, price, base, bonus in PACKS
        ],
    }
