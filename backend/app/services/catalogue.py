"""Deterministic aliases for the retail catalogue's supported product names."""
import unicodedata

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.models import Product


def name_key(name: str) -> str:
    text = unicodedata.normalize("NFKC", name).casefold().replace("\u200c", "").replace("\u200d", "")
    return " ".join("".join(
        char if unicodedata.category(char)[0] in "LMN" else " " for char in text
    ).split())


# Family labels and common variety names. Only live catalogue rows can make a match.
ALIASES = {
    "rice": ("chawal", "chaval", "chaawal", "चावल", "biyyam", "biyam", "బియ్యం"),
    "sugar": ("chini", "cheeni", "चीनी", "panchadara", "పంచదార"),
    "milk": ("doodh", "dudh", "दूध", "paalu", "palu", "పాలు"),
    "biscuits": ("biscuit", "बिस्कुट", "బిస్కెట్", "బిస్కెట్లు"),
    "cooking oil": ("edible oil", "khane ka tel", "खाने का तेल", "vanta noone", "వంట నూనె"),
    "basmati": ("बासमती", "బాస్మతి", "బాస్మతీ"),
    "sona masoori": ("sona masuri", "सोना मसूरी", "సోనా మసూరి"),
    "brown": ("ब्राउन", "బ్రౌన్"),
    "white": ("सफेद", "सफ़ेद", "తెల్ల"),
}
ALIAS_KEYS = {
    name_key(label): canonical
    for canonical, aliases in ALIASES.items()
    for label in (canonical, *aliases)
}
MAX_ALIAS_WORDS = max(len(key.split()) for key in ALIAS_KEYS)
RICE_VARIETIES = frozenset({
    "basmati", "sona masoori", "brown", "white", "raw", "parboiled", "boiled", "idli",
    "ponni", "jeera samba", "seeraga samba", "broken", "red", "black", "jasmine",
    "kolam", "steam", "sella", "matta", "organic", "long grain", "short grain",
})
RICE_PREPARATIONS = {"fried", "puffed", "flattened", "cooked", "instant", "seasoned"}


def catalogue_key(name: str) -> str:
    words = name_key(name).split()
    normalized = []
    offset = 0
    while offset < len(words):
        for size in range(min(MAX_ALIAS_WORDS, len(words) - offset), 0, -1):
            candidate = " ".join(words[offset:offset + size])
            if candidate in ALIAS_KEYS or size == 1:
                normalized.append(ALIAS_KEYS.get(candidate, candidate))
                offset += size
                break
    if normalized and normalized[0] == "rice" and " ".join(normalized[1:]) in RICE_VARIETIES:
        normalized.append(normalized.pop(0))
    key = " ".join(normalized)
    return f"{key} rice" if key in RICE_VARIETIES else key


def matching_products(db: Session, name: str) -> list[Product]:
    query = catalogue_key(name)
    if not query:
        return []
    products = db.scalars(select(Product).order_by(Product.name, Product.id))
    rice_variety = query.removesuffix(" rice")
    matches = []
    for product in products:
        key = catalogue_key(product.name)
        if key == query or (
            query == "rice" and key.endswith(" rice") and RICE_PREPARATIONS.isdisjoint(key.split())
        ) or (rice_variety in RICE_VARIETIES and key.endswith(f" {query}")):
            matches.append(product)
    return matches


def select_product(
    matches: list[Product], name: str, product_id: str | None, previous_id: str | None = None,
) -> Product | None:
    if len(matches) == 1 and (product_id is None or matches[0].id == product_id):
        return matches[0]
    return next((
        row for row in matches if row.id == product_id and (
            row.id == previous_id or name_key(row.name) == name_key(name)
        )
    ), None)
