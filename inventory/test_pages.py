import pytest

from inventory.models import Order

LIST_PAGES = ["/products/", "/stock/", "/orders/"]
ALL_PAGES = LIST_PAGES + ["/dashboard/", "/orders/new/"]


@pytest.fixture
def staff_client(client, django_user_model):
    staff = django_user_model.objects.create_user(
        username="staff", password="not-a-real-password", is_staff=True
    )
    client.force_login(staff)
    return client


@pytest.mark.django_db
@pytest.mark.parametrize("url", ALL_PAGES)
def test_pages_require_staff_login(client, url):
    response = client.get(url)

    assert response.status_code == 302
    assert "/admin/login/" in response["Location"]


@pytest.mark.django_db
def test_products_page_lists_products_with_total_stock(staff_client, stock):
    content = staff_client.get("/products/").content.decode()

    assert "Widget" in content
    assert "A1" in content


@pytest.mark.django_db
def test_stock_page_shows_warehouse_and_status(staff_client, stock):
    content = staff_client.get("/stock/").content.decode()

    assert "Main" in content
    # the fixture quantity equals the default reorder level, so it counts as low
    assert "LOW STOCK" in content


@pytest.mark.django_db
def test_orders_page_lists_orders(staff_client, stock):
    Order.objects.create(
        reference="R-100",
        product=stock.product,
        warehouse=stock.warehouse,
        quantity=1,
    )

    content = staff_client.get("/orders/").content.decode()

    assert "R-100" in content


@pytest.mark.django_db
@pytest.mark.parametrize("url", ALL_PAGES)
def test_full_page_includes_the_layout_and_menu(staff_client, stock, url):
    content = staff_client.get(url).content.decode()

    assert "<html" in content
    assert "Stock levels" in content


@pytest.mark.django_db
@pytest.mark.parametrize("url", ALL_PAGES)
def test_partial_request_returns_only_the_content(staff_client, stock, url):
    response = staff_client.get(url, headers={"X-Partial": "1"})

    assert response.status_code == 200
    assert "<html" not in response.content.decode()
    assert "StockGuard" in response["X-Title"]
    assert "X-Partial" in response["Vary"]


@pytest.mark.django_db
@pytest.mark.parametrize("url", ALL_PAGES)
def test_menu_marks_the_current_page_and_offers_sign_out(staff_client, stock, url):
    content = staff_client.get(url).content.decode()

    assert 'aria-current="page"' in content
    assert "Sign out" in content
