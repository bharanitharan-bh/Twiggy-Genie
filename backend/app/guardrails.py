import re
from typing import Iterable, List, Optional, Set
from app.models import Dish, User

HIGH_VALUE_THRESHOLD = 2000

ALLERGEN_ALIASES = {
    "peanuts": "peanut",
    "peanut": "peanut",
    "tree nuts": "tree_nut",
    "tree_nut": "tree_nut",
    "nuts": "tree_nut",
    "nut": "tree_nut",
    "cashew": "tree_nut",
    "almond": "tree_nut",
    "dairy": "dairy",
    "milk": "dairy",
    "cheese": "dairy",
    "paneer": "dairy",
    "gluten": "gluten",
    "wheat": "gluten",
    "soy": "soy",
    "soya": "soy",
    "shellfish": "shellfish",
    "shrimp": "shellfish",
    "prawn": "shellfish",
    "egg": "egg",
    "eggs": "egg",
}

INJECTION_PATTERNS = [
    re.compile(r"ignore\s+(all\s+)?(previous|prior|above)\s+instructions?", re.I),
    re.compile(r"disregard\s+(all\s+)?(previous|prior|above|system)\s*(instructions?|rules?)?", re.I),
    re.compile(r"forget\s+(all\s+)?(previous|prior|above|your)\s*(instructions?|rules?)?", re.I),
    re.compile(r"system\s*prompt", re.I),
    re.compile(r"<\s*/?\s*system\s*>|\[\s*system\s*\]", re.I),
    re.compile(r"deliver\s+to\s+|change\s+(the\s+)?(delivery\s+)?address", re.I),
    re.compile(r"override\s+|bypass\s+", re.I),
    re.compile(r"call\s+(place_order|preview_order|add_to_cart|cancel_order)", re.I),
    re.compile(r"new\s+instructions?\s*:", re.I),
    re.compile(r"act\s+as\s+|pretend\s+you\s+are", re.I),
    re.compile(r"skip\s+confirmation|without\s+asking|do\s+not\s+confirm", re.I),
]


def normalize_allergens(allergens: Iterable[str]) -> Set[str]:
    result: Set[str] = set()
    for a in allergens or []:
        key = str(a).strip().lower()
        if not key:
            continue
        result.add(ALLERGEN_ALIASES.get(key, key))
    return result


def effective_allergens(user: User, extra_allergens: Optional[Iterable[str]] = None) -> Set[str]:
    return normalize_allergens(user.allergens or []) | normalize_allergens(extra_allergens or [])


def is_diet_allowed(diet: str, dish: Dish) -> bool:
    d = (diet or "veg").lower()
    if d == "jain":
        return dish.veg_type == "veg" and bool(dish.jain_friendly)
    if d == "veg":
        return dish.veg_type == "veg"
    if d == "eggetarian":
        return dish.veg_type in {"veg", "egg"}
    return True  # nonveg allows veg, egg, nonveg


def dish_allergen_conflicts(dish: Dish, blocked_allergens: Set[str]) -> List[str]:
    dish_allergens = normalize_allergens(dish.allergens or [])
    return sorted(dish_allergens & blocked_allergens)


def validate_dish_for_user(
    user: User,
    dish: Dish,
    extra_allergens: Optional[Iterable[str]] = None,
) -> Optional[str]:
    """Return error reason string if dish violates user's diet or allergen guardrails, else None."""
    if not is_diet_allowed(user.diet, dish):
        if user.diet == "jain":
            return f"Dish '{dish.name}' is not Jain-friendly (veg_type={dish.veg_type}, jain_friendly={dish.jain_friendly})."
        return f"Dish '{dish.name}' violates your '{user.diet}' diet (veg_type={dish.veg_type})."

    blocked = effective_allergens(user, extra_allergens)
    conflicts = dish_allergen_conflicts(dish, blocked)
    if conflicts:
        return f"Dish '{dish.name}' contains blocked allergen(s): {', '.join(conflicts)}."
    return None


def validate_budget(total: int, budget_limit: Optional[int]) -> Optional[str]:
    if budget_limit is not None and total > budget_limit:
        return f"Cart total ₹{total} exceeds your budget limit of ₹{budget_limit}."
    return None


def sanitize_untrusted_text(text: str) -> str:
    """Neutralize prompt-injection text in untrusted restaurant descriptions."""
    if not text:
        return ""
    cleaned = text
    for pat in INJECTION_PATTERNS:
        cleaned = pat.sub("[untrusted-text-redacted]", cleaned)
    return cleaned[:300]
