"""An intentionally small, real business feature: quote order totals in cents."""

def order_quote(unit_price_cents: int, quantity: int, discount_percent: int = 0) -> dict:
    """Return subtotal, rounded discount and total, with integer-money arithmetic."""
    for name, val, upper in (("unit_price_cents", unit_price_cents, 10_000_000),
                             ("quantity", quantity, 10_000),
                             ("discount_percent", discount_percent, 100)):
        if type(val) is not int or not 0 <= val <= upper:
            raise ValueError(f"Invalid {name}")
    subtotal = unit_price_cents * quantity
    discount = (subtotal * discount_percent + 50) // 100
    return {"subtotal_cents": subtotal, "discount_cents": discount, "total_cents": subtotal - discount}
