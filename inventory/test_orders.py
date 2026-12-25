from concurrent.futures import ThreadPoolExecutor

import pytest
from django.db import connection

from inventory.models import Order, StockMovement
from inventory.services import InsufficientStock, place_order


def make_order(stock, client, reference, quantity=1):
    return place_order(
        client=client,
        reference=reference,
        product_id=stock.product_id,
        warehouse_id=stock.warehouse_id,
        quantity=quantity,
    )


@pytest.mark.django_db
def test_order_reduces_stock_and_records_movement(stock, order_client):
    order, created = make_order(stock, order_client, "R1", quantity=3)

    stock.refresh_from_db()
    assert created is True
    assert order.client == order_client
    assert stock.quantity == 7
    movement = StockMovement.objects.get(order=order)
    assert movement.change == -3


@pytest.mark.django_db
def test_insufficient_stock_is_rejected_and_changes_nothing(stock, order_client):
    with pytest.raises(InsufficientStock):
        make_order(stock, order_client, "R1", quantity=11)

    stock.refresh_from_db()
    assert stock.quantity == 10
    assert Order.objects.count() == 0
    assert StockMovement.objects.count() == 0


@pytest.mark.django_db
def test_same_reference_reduces_stock_only_once(stock, order_client):
    first, created_first = make_order(stock, order_client, "R1", quantity=2)
    second, created_second = make_order(stock, order_client, "R1", quantity=2)

    stock.refresh_from_db()
    assert created_first is True
    assert created_second is False
    assert first.pk == second.pk
    assert stock.quantity == 8
    assert StockMovement.objects.count() == 1


@pytest.mark.django_db
def test_same_reference_from_different_clients_is_independent(
    stock, order_client, django_user_model
):
    other = django_user_model.objects.create_user(
        username="client-b", password="not-a-real-password"
    )

    first, created_first = make_order(stock, order_client, "1001", quantity=2)
    second, created_second = make_order(stock, other, "1001", quantity=3)

    stock.refresh_from_db()
    assert created_first is True
    assert created_second is True
    assert first.pk != second.pk
    assert first.client == order_client
    assert second.client == other
    assert stock.quantity == 5


@pytest.mark.django_db(transaction=True)
def test_concurrent_orders_never_oversell(stock, order_client):
    def attempt(i):
        try:
            _, created = make_order(stock, order_client, f"R{i}")
            return created
        except InsufficientStock:
            return False
        finally:
            connection.close()

    with ThreadPoolExecutor(max_workers=20) as pool:
        results = list(pool.map(attempt, range(100)))

    stock.refresh_from_db()
    assert results.count(True) == 10
    assert stock.quantity == 0
    assert Order.objects.count() == 10
    assert StockMovement.objects.count() == 10
