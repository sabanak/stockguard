from django.db import IntegrityError, transaction

from .models import Delivery, Order, StockLevel, StockMovement


class InsufficientStock(Exception):
    """Raised when a warehouse does not hold enough units for an order."""


def place_order(*, client, reference, product_id, warehouse_id, quantity):
    """Create an order and reduce stock safely.

    The reference is unique per client, so two clients can use the same
    reference without affecting each other. Returns (order, created).
    created is False when this client already used the reference, so a
    repeated request never reduces stock twice.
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
        existing = Order.objects.filter(client=client, reference=reference).first()
        if existing is not None:
            return existing, False

        if stock.quantity < quantity:
            raise InsufficientStock(
                f"requested {quantity}, only {stock.quantity} available"
            )

        try:
            # A savepoint, so a clash does not poison the whole transaction
            with transaction.atomic():
                order = Order.objects.create(
                    client=client,
                    reference=reference,
                    product_id=product_id,
                    warehouse_id=warehouse_id,
                    quantity=quantity,
                )
        except IntegrityError:
            # The same client and reference arrived at the same moment for a
            # different stock line. Return the order that won, not a 500.
            return Order.objects.get(client=client, reference=reference), False

        stock.quantity -= quantity
        stock.save(update_fields=["quantity"])
        StockMovement.objects.create(
            stock=stock,
            change=-quantity,
            order=order,
            reason=StockMovement.Reason.SALE,
            user=client,
        )

    return order, True


def receive_stock(*, user, reference, stock_id, quantity):
    """Add delivered stock safely and record who received it.

    The reference is unique per user, so a repeated submit never adds the
    stock twice. Returns (delivery, created).
    """
    if quantity <= 0:
        raise ValueError("quantity must be greater than zero")

    with transaction.atomic():
        stock = StockLevel.objects.select_for_update().get(pk=stock_id)

        existing = Delivery.objects.filter(
            received_by=user, reference=reference
        ).first()
        if existing is not None:
            return existing, False

        try:
            with transaction.atomic():
                delivery = Delivery.objects.create(
                    received_by=user,
                    reference=reference,
                    stock=stock,
                    quantity=quantity,
                )
        except IntegrityError:
            return Delivery.objects.get(received_by=user, reference=reference), False

        stock.quantity += quantity
        stock.save(update_fields=["quantity"])
        StockMovement.objects.create(
            stock=stock,
            change=quantity,
            delivery=delivery,
            reason=StockMovement.Reason.DELIVERY,
            user=user,
        )

    return delivery, True
