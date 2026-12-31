import uuid
from http import HTTPStatus

import pytest
from django.urls import reverse

from inventory.models import StockMovement
from inventory.pages import PARTIAL_HEADER, PARTIAL_VALUE

URL = reverse("receive-stock")
INVALID_QUANTITY = 0


def post_delivery(client, stock, quantity, reference=None, **extra):
    data = {
        "stock": stock.pk,
        "quantity": quantity,
        "reference": reference or uuid.uuid4().hex,
    }
    return client.post(URL, data, **extra)


@pytest.mark.django_db
def test_page_requires_staff_login(client):
    response = client.get(URL)

    assert response.status_code == HTTPStatus.FOUND
    assert reverse("admin:login") in response["Location"]


@pytest.mark.django_db
def test_page_shows_the_delivery_form(staff_client, stock):
    response = staff_client.get(URL)

    assert response.status_code == HTTPStatus.OK
    assert "Receive stock" in response.content.decode()


@pytest.mark.django_db
def test_receiving_adds_stock_and_shows_a_message(staff_client, stock):
    starting = stock.quantity
    quantity = starting // 2
    reference = uuid.uuid4().hex

    response = post_delivery(staff_client, stock, quantity, reference)

    stock.refresh_from_db()
    assert reference in response.content.decode()
    assert stock.quantity == starting + quantity
    assert StockMovement.objects.filter(change=quantity).count() == 1


@pytest.mark.django_db
def test_submitting_the_same_reference_twice_adds_stock_once(staff_client, stock):
    starting = stock.quantity
    quantity = starting // 2
    reference = uuid.uuid4().hex

    post_delivery(staff_client, stock, quantity, reference)
    second = post_delivery(staff_client, stock, quantity, reference)

    stock.refresh_from_db()
    assert "already received" in second.content.decode()
    assert stock.quantity == starting + quantity


@pytest.mark.django_db
def test_invalid_quantity_is_rejected(staff_client, stock):
    starting = stock.quantity

    response = post_delivery(staff_client, stock, INVALID_QUANTITY)

    stock.refresh_from_db()
    assert "Please fix" in response.content.decode()
    assert stock.quantity == starting


@pytest.mark.django_db
def test_partial_request_returns_only_the_panel(staff_client, stock):
    response = post_delivery(
        staff_client,
        stock,
        stock.quantity // 2,
        headers={PARTIAL_HEADER: PARTIAL_VALUE},
    )

    content = response.content.decode()
    assert response.status_code == HTTPStatus.OK
    assert "<html" not in content
    assert "Receive stock" in content
