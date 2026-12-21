import pytest

from inventory.alerts import check_low_stock
from inventory.models import LowStockAlert, StockLevel


def set_quantity(stock, quantity):
    StockLevel.objects.filter(pk=stock.pk).update(quantity=quantity)


@pytest.mark.django_db
def test_no_alert_when_stock_is_healthy(stock):
    set_quantity(stock, 50)

    assert check_low_stock() == (0, 0)
    assert LowStockAlert.objects.count() == 0


@pytest.mark.django_db
def test_low_stock_opens_an_alert(stock):
    set_quantity(stock, 5)

    assert check_low_stock() == (1, 0)
    alert = LowStockAlert.objects.get()
    assert alert.stock_id == stock.pk
    assert alert.quantity_at_alert == 5
    assert alert.resolved_at is None


@pytest.mark.django_db
def test_running_twice_does_not_duplicate_the_alert(stock):
    set_quantity(stock, 5)

    check_low_stock()
    assert check_low_stock() == (0, 0)
    assert LowStockAlert.objects.count() == 1


@pytest.mark.django_db
def test_alert_resolves_when_stock_recovers_and_reopens_later(stock):
    set_quantity(stock, 5)
    check_low_stock()

    set_quantity(stock, 50)
    assert check_low_stock() == (0, 1)
    assert LowStockAlert.objects.get().resolved_at is not None

    set_quantity(stock, 3)
    assert check_low_stock() == (1, 0)
    assert LowStockAlert.objects.count() == 2
