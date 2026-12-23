import pytest

from inventory.models import Order, StockMovement

URL = "/orders/new/"


@pytest.fixture
def staff_client(client, django_user_model):
    staff = django_user_model.objects.create_user(
        username="staff", password="not-a-real-password", is_staff=True
    )
    client.force_login(staff)
    return client


def post_order(client, stock, reference="WEB-1", quantity=2, **extra):
    data = {"stock": stock.pk, "quantity": quantity, "reference": reference}
    return client.post(URL, data, **extra)


@pytest.mark.django_db
def test_page_requires_staff_login(client):
    response = client.get(URL)

    assert response.status_code == 302
    assert "/admin/login/" in response["Location"]


@pytest.mark.django_db
def test_page_shows_the_order_form(staff_client, stock):
    response = staff_client.get(URL)

    assert response.status_code == 200
    assert "Place order" in response.content.decode()


@pytest.mark.django_db
def test_placing_an_order_reduces_stock_and_records_movement(staff_client, stock):
    response = post_order(staff_client, stock, quantity=3)

    stock.refresh_from_db()
    assert response.status_code == 200
    assert "WEB-1 placed" in response.content.decode()
    assert stock.quantity == 7
    assert StockMovement.objects.filter(change=-3).count() == 1


@pytest.mark.django_db
def test_not_enough_stock_shows_a_message_and_changes_nothing(staff_client, stock):
    response = post_order(staff_client, stock, quantity=11)

    stock.refresh_from_db()
    assert "Not enough stock" in response.content.decode()
    assert stock.quantity == 10
    assert Order.objects.count() == 0


@pytest.mark.django_db
def test_submitting_the_same_reference_twice_reduces_stock_once(staff_client, stock):
    post_order(staff_client, stock, quantity=2)
    second = post_order(staff_client, stock, quantity=2)

    stock.refresh_from_db()
    assert "already placed" in second.content.decode()
    assert stock.quantity == 8
    assert Order.objects.count() == 1


@pytest.mark.django_db
def test_invalid_quantity_is_rejected(staff_client, stock):
    response = post_order(staff_client, stock, quantity=0)

    stock.refresh_from_db()
    assert "Please fix" in response.content.decode()
    assert stock.quantity == 10


@pytest.mark.django_db
def test_partial_request_returns_only_the_panel(staff_client, stock):
    response = post_order(staff_client, stock, headers={"X-Partial": "1"})

    content = response.content.decode()
    assert response.status_code == 200
    assert "<html" not in content
    assert "Place order" in content
