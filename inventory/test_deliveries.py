import uuid
from concurrent.futures import ThreadPoolExecutor
from http import HTTPStatus

import pytest
from django.db import connection
from django.urls import reverse

from inventory.models import Delivery, StockMovement
from inventory.services import receive_stock


def receive(stock, user, quantity, reference=None):
    return receive_stock(
        user=user,
        reference=reference or uuid.uuid4().hex,
        stock_id=stock.pk,
        quantity=quantity,
    )


@pytest.mark.django_db
def test_delivery_adds_stock_and_records_a_delivery_movement(stock, make_user):
    user = make_user()
    starting = stock.quantity
    quantity = starting // 2

    delivery, created = receive(stock, user, quantity)

    stock.refresh_from_db()
    movement = StockMovement.objects.get(delivery=delivery)
    assert created is True
    assert stock.quantity == starting + quantity
    assert movement.change == quantity
    assert movement.reason == StockMovement.Reason.DELIVERY
    assert movement.user == user


@pytest.mark.django_db
def test_same_reference_adds_stock_only_once(stock, make_user):
    user = make_user()
    starting = stock.quantity
    quantity = starting // 2
    reference = uuid.uuid4().hex

    first, created_first = receive(stock, user, quantity, reference)
    second, created_second = receive(stock, user, quantity, reference)

    stock.refresh_from_db()
    assert created_first is True
    assert created_second is False
    assert first.pk == second.pk
    assert stock.quantity == starting + quantity
    assert StockMovement.objects.count() == Delivery.objects.count()


@pytest.mark.django_db
def test_same_reference_from_different_users_is_independent(stock, make_user):
    starting = stock.quantity
    reference = uuid.uuid4().hex
    users = [make_user(), make_user()]
    quantity = starting // 4

    results = [receive(stock, user, quantity, reference) for user in users]

    stock.refresh_from_db()
    assert [created for _, created in results] == [True] * len(users)
    assert stock.quantity == starting + quantity * len(users)


@pytest.mark.django_db
def test_a_quantity_of_zero_is_rejected(stock, make_user):
    with pytest.raises(ValueError):
        receive(stock, make_user(), 0)

    assert Delivery.objects.count() == 0


@pytest.mark.django_db(transaction=True)
def test_simultaneous_deliveries_add_up_exactly(stock, make_user):
    user = make_user()
    starting = stock.quantity
    quantity = starting // 2
    attempts = starting

    def attempt(_):
        try:
            return receive(stock, user, quantity)[1]
        finally:
            connection.close()

    with ThreadPoolExecutor(max_workers=attempts) as pool:
        created = list(pool.map(attempt, range(attempts)))

    stock.refresh_from_db()
    assert all(created)
    assert stock.quantity == starting + attempts * quantity
    assert Delivery.objects.count() == attempts
    assert StockMovement.objects.count() == attempts


@pytest.mark.django_db
def test_deliveries_cannot_be_added_changed_or_deleted_in_the_admin(
    admin_client, stock, make_user
):
    delivery, _ = receive(stock, make_user(), stock.quantity // 2)

    add = admin_client.get(reverse("admin:inventory_delivery_add"))
    change = admin_client.post(
        reverse("admin:inventory_delivery_change", args=[delivery.pk]), {}
    )
    delete = admin_client.get(
        reverse("admin:inventory_delivery_delete", args=[delivery.pk])
    )

    codes = {add.status_code, change.status_code, delete.status_code}
    assert codes == {HTTPStatus.FORBIDDEN}
