from concurrent.futures import ThreadPoolExecutor

import pytest
from django.db import connection

from inventory.models import Order, Product, StockLevel, StockMovement, Warehouse
from inventory.services import InsufficientStock, place_order


@pytest.fixture
def stock():
    product = Product.objects.create(sku="A1", name="Widget")
    warehouse = Warehouse.objects.create(name="Main")
    return StockLevel.objects.create(product=product, warehouse=warehouse, quantity=10)


def make_order(stock, reference, quantity=1):
    return place_order(
        reference=reference,
        product_id=stock.product_id,
        warehouse_id=stock.warehouse_id,
        quantity=quantity,
    )


@pytest.mark.django_db
def test_order_reduces_stock_and_records_movement(stock):
    order, created = make_order(stock, "R1", quantity=3)

    stock.refresh_from_db()
    assert created is True
    assert stock.quantity == 7
    movement = StockMovement.objects.get(order=order)
    assert movement.change == -3


@pytest.mark.django_db
def test_insufficient_stock_is_rejected_and_changes_nothing(stock):
    with pytest.raises(InsufficientStock):
        make_order(stock, "R1", quantity=11)

    stock.refresh_from_db()
    assert stock.quantity == 10
    assert Order.objects.count() == 0
    assert StockMovement.objects.count() == 0


@pytest.mark.django_db
def test_same_reference_reduces_stock_only_once(stock):
    first, created_first = make_order(stock, "R1", quantity=2)
    second, created_second = make_order(stock, "R1", quantity=2)

    stock.refresh_from_db()
    assert created_first is True
    assert created_second is False
    assert first.pk == second.pk
    assert stock.quantity == 8
    assert StockMovement.objects.count() == 1


@pytest.mark.django_db(transaction=True)
def test_concurrent_orders_never_oversell(stock):
    def attempt(i):
        try:
            _, created = make_order(stock, f"R{i}")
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
