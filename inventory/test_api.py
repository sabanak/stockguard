import secrets
import uuid

import pytest
from django.urls import reverse
from rest_framework import status
from rest_framework.test import APIClient

from inventory.models import Order, Product, StockMovement

URL = reverse("order-create")
JSON = "json"
INVALID_QUANTITY = 0


def reference():
    return uuid.uuid4().hex


def payload(stock, ref, quantity):
    return {
        "reference": ref,
        "product_id": stock.product_id,
        "warehouse_id": stock.warehouse_id,
        "quantity": quantity,
    }


def post(client, data):
    return client.post(URL, data, format=JSON)


@pytest.mark.django_db
def test_new_order_returns_created_and_reduces_stock(api_client, stock):
    starting = stock.quantity
    quantity = starting // 2

    response = post(api_client, payload(stock, reference(), quantity))

    stock.refresh_from_db()
    assert response.status_code == status.HTTP_201_CREATED
    assert response.json()["quantity"] == quantity
    assert stock.quantity == starting - quantity


@pytest.mark.django_db
def test_repeated_reference_returns_ok_and_reduces_stock_once(api_client, stock):
    starting = stock.quantity
    quantity = starting // 2
    ref = reference()

    first = post(api_client, payload(stock, ref, quantity))
    second = post(api_client, payload(stock, ref, quantity))

    stock.refresh_from_db()
    assert first.status_code == status.HTTP_201_CREATED
    assert second.status_code == status.HTTP_200_OK
    assert stock.quantity == starting - quantity
    assert StockMovement.objects.count() == Order.objects.count()


@pytest.mark.django_db
def test_insufficient_stock_returns_conflict(api_client, stock):
    starting = stock.quantity

    response = post(api_client, payload(stock, reference(), starting + 1))

    stock.refresh_from_db()
    assert response.status_code == status.HTTP_409_CONFLICT
    assert stock.quantity == starting


@pytest.mark.django_db
def test_unknown_stock_record_returns_not_found(api_client, stock):
    data = payload(stock, reference(), stock.quantity // 2)
    data["product_id"] = Product.objects.latest("pk").pk + 1

    response = post(api_client, data)

    assert response.status_code == status.HTTP_404_NOT_FOUND


@pytest.mark.django_db
def test_invalid_quantity_returns_bad_request(api_client, stock):
    response = post(api_client, payload(stock, reference(), INVALID_QUANTITY))

    assert response.status_code == status.HTTP_400_BAD_REQUEST


@pytest.mark.django_db
def test_request_without_token_is_rejected(stock):
    starting = stock.quantity

    response = post(APIClient(), payload(stock, reference(), starting // 2))

    stock.refresh_from_db()
    assert response.status_code == status.HTTP_401_UNAUTHORIZED
    assert stock.quantity == starting
    assert Order.objects.count() == 0


@pytest.mark.django_db
def test_request_with_wrong_token_is_rejected(stock):
    starting = stock.quantity
    client = APIClient()
    client.credentials(HTTP_AUTHORIZATION=f"Token {secrets.token_hex(20)}")

    response = post(client, payload(stock, reference(), starting // 2))

    stock.refresh_from_db()
    assert response.status_code == status.HTTP_401_UNAUTHORIZED
    assert stock.quantity == starting
    assert Order.objects.count() == 0


@pytest.mark.django_db
def test_session_login_alone_does_not_authenticate(stock, make_user):
    client = APIClient()
    client.force_login(make_user(is_staff=True))

    response = post(client, payload(stock, reference(), stock.quantity // 2))

    assert response.status_code == status.HTTP_401_UNAUTHORIZED


@pytest.mark.django_db
def test_same_reference_from_different_clients_creates_two_orders(
    api_client, stock, make_user
):
    other_client = APIClient()
    other_client.force_authenticate(user=make_user())
    shared = reference()
    starting = stock.quantity
    first_quantity = starting // 4
    second_quantity = starting // 2

    placed = [
        post(api_client, payload(stock, shared, first_quantity)),
        post(other_client, payload(stock, shared, second_quantity)),
    ]

    stock.refresh_from_db()
    assert [r.status_code for r in placed] == [status.HTTP_201_CREATED] * len(placed)
    assert stock.quantity == starting - first_quantity - second_quantity
    assert Order.objects.count() == len(placed)
