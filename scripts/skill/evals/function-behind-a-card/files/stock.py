"""The stock of a shop."""

STOCK = {"scarf": 12, "hat": 0}


def stock(article: str) -> int:
    """Say how many pieces of an article are left."""
    return STOCK.get(article, 0)


def reserve(article: str, pieces: int) -> str:
    """Keep pieces of an article for the customer."""
    if pieces < 1 or STOCK.get(article, 0) < pieces:
        raise ValueError("not enough pieces left")
    STOCK[article] -= pieces
    return f"{pieces} reserved"
