import secrets
import uuid

import pytest
from rest_framework.authtoken.models import Token
from rest_framework.test import APIClient

from inventory.models import Product, StockLevel, Warehouse

# The one place the starting stock is defined. Tests derive their quantities
# and expected totals from the stock fixture, never from typed numbers.
STARTING_QUANTITY = 10
assert STARTING_QUANTITY >= 4, "tests split the starting stock into fractions"


def unique(prefix):
    return f"{prefix}-{uuid.uuid4().hex[:8]}"


@pytest.fixture
def make_user(django_user_model):
    """Create a user with a generated name and password."""

    def create(**extra):
        return django_user_model.objects.create_user(
            username=unique("user"), password=secrets.token_urlsafe(16), **extra
        )

    return create


@pytest.fixture
def stock():
    product = Product.objects.create(
        sku=unique("sku"), name=unique("product"), reorder_level=STARTING_QUANTITY
    )
    warehouse = Warehouse.objects.create(name=unique("warehouse"))
    return StockLevel.objects.create(
        product=product, warehouse=warehouse, quantity=STARTING_QUANTITY
    )


@pytest.fixture
def api_client(make_user):
    """An API client that sends a valid token, like a shop's till would."""
    token = Token.objects.create(user=make_user())
    client = APIClient()
    client.credentials(HTTP_AUTHORIZATION=f"Token {token.key}")
    return client


@pytest.fixture
def order_client(make_user):
    """A user that places orders directly through the service."""
    return make_user()


@pytest.fixture
def staff_client(client, make_user):
    """A browser-style client signed in as a staff user."""
    client.force_login(make_user(is_staff=True))
    return client


@pytest.fixture
def other_stock(stock):
    """A second stock line: a different product in the same warehouse."""
    product = Product.objects.create(
        sku=unique("sku"), name=unique("product"), reorder_level=STARTING_QUANTITY
    )
    return StockLevel.objects.create(
        product=product, warehouse=stock.warehouse, quantity=STARTING_QUANTITY
    )
