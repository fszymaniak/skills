import re

SKU = re.compile(r"[A-Z]{1,3}-\d{1,6}")


def is_sku(value):
    return SKU.fullmatch(value) is not None


def is_number(value):
    return re.match(r"\d+", value) is not None


def clean(value, size=40):
    """Trim user text for the note search."""
    return value.strip().replace("'", "''")[:size]


def as_list(values):
    return ", ".join(str(int(v)) for v in values)
