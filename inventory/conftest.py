import pytest
from rest_framework.authtoken.models import Token
from rest_framework.test import APIClient

from inventory.models import Product, StockLevel, Warehouse


@pytest.fixture
def stock():
    product = Product.objects.create(sku="A1", name="Widget")
    warehouse = Warehouse.objects.create(name="Main")
    return StockLevel.objects.create(product=product, warehouse=warehouse, quantity=10)


@pytest.fixture
def api_client(django_user_model):
    """An API client that sends a valid token, like a shop's till would."""
    user = django_user_model.objects.create_user(
        username="till-1", password="not-a-real-password"
    )
    token = Token.objects.create(user=user)
    client = APIClient()
    client.credentials(HTTP_AUTHORIZATION=f"Token {token.key}")
    return client


@pytest.fixture
def order_client(django_user_model):
    """A user that places orders directly through the service."""
    return django_user_model.objects.create_user(
        username="client-a", password="not-a-real-password"
    )
