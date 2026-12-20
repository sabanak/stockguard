from django.db import transaction

from .models import Order, StockLevel, StockMovement


class InsufficientStock(Exception):
    """Raised when a warehouse does not hold enough units for an order."""


def place_order(*, reference, product_id, warehouse_id, quantity):
    """Create an order and reduce stock safely.

    Returns (order, created). created is False when the same reference was
    already processed, so a repeated request never reduces stock twice.
    """
    if quantity <= 0:
        raise ValueError("quantity must be greater than zero")

    with transaction.atomic():
        # Lock the stock row: concurrent orders for the same product and
        # warehouse now run one after another instead of overlapping.
        stock = StockLevel.objects.select_for_update().get(
            product_id=product_id, warehouse_id=warehouse_id
        )

        # Checked after the lock, so a duplicate waits for the first request
        # to finish and then sees its committed order.
        existing = Order.objects.filter(reference=reference).first()
        if existing is not None:
            return existing, False

        if stock.quantity < quantity:
            raise InsufficientStock(
                f"requested {quantity}, only {stock.quantity} available"
            )

        order = Order.objects.create(
            reference=reference,
            product_id=product_id,
            warehouse_id=warehouse_id,
            quantity=quantity,
        )
        stock.quantity -= quantity
        stock.save(update_fields=["quantity"])
        StockMovement.objects.create(stock=stock, change=-quantity, order=order)

    return order, True
