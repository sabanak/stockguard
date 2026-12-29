import uuid

import pytest

from inventory.models import Order, StockMovement
from inventory.services import place_order


@pytest.mark.django_db
def test_duplicate_that_slips_past_the_check_returns_the_winning_order(
    stock, other_stock, order_client, monkeypatch
):
    reference = uuid.uuid4().hex
    quantity = stock.quantity // 2
    other_starting = other_stock.quantity

    first, created_first = place_order(
        client=order_client,
        reference=reference,
        product_id=stock.product_id,
        warehouse_id=stock.warehouse_id,
        quantity=quantity,
    )

    # Two requests with the same client and reference can both pass the
    # duplicate check when they lock different stock lines. Simulate that by
    # making the check miss once, so the database constraint has to catch it.
    real_filter = Order.objects.filter
    misses = [True]

    def filter_that_misses_once(*args, **kwargs):
        if misses:
            misses.pop()
            return Order.objects.none()
        return real_filter(*args, **kwargs)

    monkeypatch.setattr(Order.objects, "filter", filter_that_misses_once)

    second, created_second = place_order(
        client=order_client,
        reference=reference,
        product_id=other_stock.product_id,
        warehouse_id=other_stock.warehouse_id,
        quantity=quantity,
    )

    other_stock.refresh_from_db()
    assert created_first is True
    assert created_second is False
    assert second.pk == first.pk
    assert Order.objects.count() == 1
    assert StockMovement.objects.count() == 1
    assert other_stock.quantity == other_starting
