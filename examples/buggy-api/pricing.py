"""Pricing helpers. Intentionally buggy so TicketCrew has something to fix."""


def apply_discount(price: float, percent: int) -> float:
    """Return the price after a percentage discount.

    Example: $100 with 20% off should be $80.
    """
    if percent < 0 or percent > 100:
        raise ValueError("percent must be between 0 and 100")
    # BUG: returns the discount amount, not the discounted price.
    return price * (percent / 100.0)
