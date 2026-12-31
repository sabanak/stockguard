import pytest
from django.urls import reverse

from inventory.config import option
from inventory.models import Order
from inventory.pages import PARTIAL_HEADER, PARTIAL_VALUE, TITLE_HEADER
from inventory.status import LABELS, LOW

LIST_PAGES = ["products", "stock", "orders"]
ALL_PAGES = LIST_PAGES + ["dashboard", "order-new", "receive-stock"]
PARTIAL = {PARTIAL_HEADER: PARTIAL_VALUE}


@pytest.mark.django_db
@pytest.mark.parametrize("name", ALL_PAGES)
def test_pages_require_staff_login(client, name):
    response = client.get(reverse(name))

    assert response.status_code == 302
    assert reverse("admin:login") in response["Location"]


@pytest.mark.django_db
def test_products_page_lists_products_with_total_stock(staff_client, stock):
    content = staff_client.get(reverse("products")).content.decode()

    assert stock.product.name in content
    assert stock.product.sku in content


@pytest.mark.django_db
def test_stock_page_shows_warehouse_and_status(staff_client, stock):
    content = staff_client.get(reverse("stock")).content.decode()

    assert stock.warehouse.name in content
    # the fixture quantity equals the default reorder level, so it counts as low
    assert LABELS[LOW] in content


@pytest.mark.django_db
def test_orders_page_lists_orders(staff_client, stock):
    order = Order.objects.create(
        reference="R-100",
        product=stock.product,
        warehouse=stock.warehouse,
        quantity=1,
    )

    content = staff_client.get(reverse("orders")).content.decode()

    assert order.reference in content


@pytest.mark.django_db
@pytest.mark.parametrize("name", ALL_PAGES)
def test_full_page_includes_the_layout_and_menu_links(staff_client, stock, name):
    content = staff_client.get(reverse(name)).content.decode()

    assert "<html" in content
    for route in ALL_PAGES:
        assert reverse(route) in content


@pytest.mark.django_db
@pytest.mark.parametrize("name", ALL_PAGES)
def test_partial_request_returns_only_the_content(staff_client, stock, name):
    response = staff_client.get(reverse(name), headers=PARTIAL)

    assert response.status_code == 200
    assert "<html" not in response.content.decode()
    assert option("SITE_NAME") in response[TITLE_HEADER]
    assert PARTIAL_HEADER in response["Vary"]


@pytest.mark.django_db
@pytest.mark.parametrize("name", ALL_PAGES)
def test_menu_marks_the_current_page_and_offers_sign_out(staff_client, stock, name):
    content = staff_client.get(reverse(name)).content.decode()

    assert 'aria-current="page"' in content
    assert "Sign out" in content
