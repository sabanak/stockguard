import pytest
from rest_framework.test import APIClient

from inventory.models import Order, StockMovement

URL = "/api/orders/"


def payload(stock, reference="R1", quantity=1):
    return {
        "reference": reference,
        "product_id": stock.product_id,
        "warehouse_id": stock.warehouse_id,
        "quantity": quantity,
    }


@pytest.mark.django_db
def test_new_order_returns_201_and_reduces_stock(api_client, stock):
    response = api_client.post(URL, payload(stock, quantity=3), format="json")

    stock.refresh_from_db()
    assert response.status_code == 201
    assert response.json()["quantity"] == 3
    assert stock.quantity == 7


@pytest.mark.django_db
def test_repeated_reference_returns_200_and_reduces_stock_once(api_client, stock):
    first = api_client.post(URL, payload(stock, quantity=2), format="json")
    second = api_client.post(URL, payload(stock, quantity=2), format="json")

    stock.refresh_from_db()
    assert first.status_code == 201
    assert second.status_code == 200
    assert stock.quantity == 8
    assert StockMovement.objects.count() == 1


@pytest.mark.django_db
def test_insufficient_stock_returns_409(api_client, stock):
    response = api_client.post(URL, payload(stock, quantity=11), format="json")

    stock.refresh_from_db()
    assert response.status_code == 409
    assert stock.quantity == 10


@pytest.mark.django_db
def test_unknown_stock_record_returns_404(api_client, stock):
    data = payload(stock)
    data["product_id"] = 99999
    response = api_client.post(URL, data, format="json")

    assert response.status_code == 404


@pytest.mark.django_db
def test_invalid_quantity_returns_400(api_client, stock):
    response = api_client.post(URL, payload(stock, quantity=0), format="json")

    assert response.status_code == 400


@pytest.mark.django_db
def test_request_without_token_is_rejected(stock):
    response = APIClient().post(URL, payload(stock, quantity=3), format="json")

    stock.refresh_from_db()
    assert response.status_code == 401
    assert stock.quantity == 10
    assert Order.objects.count() == 0


@pytest.mark.django_db
def test_request_with_wrong_token_is_rejected(stock):
    client = APIClient()
    client.credentials(HTTP_AUTHORIZATION="Token not-a-real-token")

    response = client.post(URL, payload(stock, quantity=3), format="json")

    stock.refresh_from_db()
    assert response.status_code == 401
    assert stock.quantity == 10
    assert Order.objects.count() == 0


@pytest.mark.django_db
def test_same_reference_from_different_clients_creates_two_orders(
    api_client, stock, django_user_model
):
    other = django_user_model.objects.create_user(
        username="till-2", password="not-a-real-password"
    )
    other_client = APIClient()
    other_client.force_authenticate(user=other)

    first = api_client.post(URL, payload(stock, "1001", quantity=2), format="json")
    second = other_client.post(URL, payload(stock, "1001", quantity=3), format="json")

    stock.refresh_from_db()
    assert first.status_code == 201
    assert second.status_code == 201
    assert stock.quantity == 5
    assert Order.objects.count() == 2
