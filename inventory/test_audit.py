import uuid
from http import HTTPStatus

import pytest
from django.urls import reverse

from inventory.models import Product, StockLevel, StockMovement
from inventory.services import place_order


def place(stock, client, quantity):
    return place_order(
        client=client,
        reference=uuid.uuid4().hex,
        product_id=stock.product_id,
        warehouse_id=stock.warehouse_id,
        quantity=quantity,
    )


def stock_form(stock, quantity):
    return {
        "product": stock.product_id,
        "warehouse": stock.warehouse_id,
        "quantity": quantity,
    }


@pytest.mark.django_db
def test_order_records_a_sale_movement_with_the_client(stock, order_client):
    order, _ = place(stock, order_client, stock.quantity // 2)

    movement = StockMovement.objects.get(order=order)
    assert movement.reason == StockMovement.Reason.SALE
    assert movement.user == order_client
    assert movement.change == -order.quantity


@pytest.mark.django_db
def test_changing_a_quantity_in_the_admin_records_a_correction(
    admin_client, admin_user, stock
):
    starting = stock.quantity
    new_quantity = starting + starting // 2

    response = admin_client.post(
        reverse("admin:inventory_stocklevel_change", args=[stock.pk]),
        stock_form(stock, new_quantity),
    )

    stock.refresh_from_db()
    movement = StockMovement.objects.get()
    assert response.status_code == HTTPStatus.FOUND
    assert stock.quantity == new_quantity
    assert movement.change == new_quantity - starting
    assert movement.reason == StockMovement.Reason.CORRECTION
    assert movement.user == admin_user


@pytest.mark.django_db
def test_saving_without_changing_the_quantity_records_nothing(admin_client, stock):
    response = admin_client.post(
        reverse("admin:inventory_stocklevel_change", args=[stock.pk]),
        stock_form(stock, stock.quantity),
    )

    assert response.status_code == HTTPStatus.FOUND
    assert StockMovement.objects.count() == 0


@pytest.mark.django_db
def test_adding_a_stock_line_in_the_admin_records_the_opening_quantity(
    admin_client, admin_user, stock
):
    token = uuid.uuid4().hex[:8]
    product = Product.objects.create(sku=f"sku-{token}", name=f"product-{token}")

    response = admin_client.post(
        reverse("admin:inventory_stocklevel_add"),
        {
            "product": product.pk,
            "warehouse": stock.warehouse_id,
            "quantity": stock.quantity,
        },
    )

    created = StockLevel.objects.get(product=product)
    movement = StockMovement.objects.get(stock=created)
    assert response.status_code == HTTPStatus.FOUND
    assert movement.change == created.quantity
    assert movement.reason == StockMovement.Reason.CORRECTION
    assert movement.user == admin_user


@pytest.mark.django_db
@pytest.mark.parametrize("model", ["order", "stockmovement"])
def test_orders_and_movements_cannot_be_added_changed_or_deleted(
    admin_client, stock, order_client, model
):
    order, _ = place(stock, order_client, stock.quantity // 2)
    record = {"order": order, "stockmovement": StockMovement.objects.get(order=order)}[
        model
    ]

    add = admin_client.get(reverse(f"admin:inventory_{model}_add"))
    change = admin_client.post(
        reverse(f"admin:inventory_{model}_change", args=[record.pk]), {}
    )
    delete = admin_client.get(
        reverse(f"admin:inventory_{model}_delete", args=[record.pk])
    )

    codes = {add.status_code, change.status_code, delete.status_code}
    assert codes == {HTTPStatus.FORBIDDEN}


@pytest.mark.django_db
def test_a_stock_line_with_history_cannot_be_deleted(admin_client, stock, order_client):
    place(stock, order_client, stock.quantity // 2)

    admin_client.post(
        reverse("admin:inventory_stocklevel_delete", args=[stock.pk]),
        {"post": "yes"},
    )

    assert StockLevel.objects.filter(pk=stock.pk).exists()
