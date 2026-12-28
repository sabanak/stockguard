LOW = "low"
OK = "ok"
LABELS = {LOW: "LOW STOCK", OK: "HEALTHY"}


def stock_status(stock):
    """LOW when the quantity is at or below the product's reorder level."""
    return LOW if stock.quantity <= stock.product.reorder_level else OK


def percent(part, whole):
    """Whole-number percentage of part in whole, capped at 100, 0 if whole is 0."""
    if not whole:
        return 0
    return min(100, round(100 * part / whole))
