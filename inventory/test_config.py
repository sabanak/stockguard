import pytest
from django.urls import reverse

from inventory.forms import new_reference
from inventory.models import Order, Product, StockLevel


def configure(settings, **changes):
    settings.STOCKGUARD = {**settings.STOCKGUARD, **changes}


def test_reference_uses_the_configured_prefix_and_length(settings):
    configure(settings, REFERENCE_PREFIX="POS", REFERENCE_LENGTH=6)

    prefix, token = new_reference().split("-", 1)

    assert prefix == "POS"
    assert len(token) == 6


@pytest.mark.django_db
def test_chart_rows_follow_the_configured_limit(staff_client, stock, settings):
    other = Product.objects.create(sku="B1", name="Gadget")
    StockLevel.objects.create(product=other, warehouse=stock.warehouse, quantity=50)
    configure(settings, CHART_ROWS=1)

    response = staff_client.get(reverse("dashboard"))

    assert len(response.context["chart_items"]) == 1


@pytest.mark.django_db
def test_refresh_interval_comes_from_settings(staff_client, settings):
    configure(settings, DASHBOARD_REFRESH_SECONDS=7)

    content = staff_client.get(reverse("dashboard")).content.decode()

    assert 'data-refresh="7"' in content


@pytest.mark.django_db
def test_order_list_follows_the_configured_limit(staff_client, stock, settings):
    for number in range(3):
        Order.objects.create(
            reference=f"R-{number}",
            product=stock.product,
            warehouse=stock.warehouse,
            quantity=1,
        )
    configure(settings, ORDER_LIST_LIMIT=2)

    response = staff_client.get(reverse("orders"))

    assert len(response.context["rows"]) == 2


def test_delivery_reference_uses_its_own_prefix(settings):
    configure(settings, DELIVERY_REFERENCE_PREFIX="GRN")

    prefix, _ = new_reference("DELIVERY_REFERENCE_PREFIX").split("-", 1)

    assert prefix == "GRN"
