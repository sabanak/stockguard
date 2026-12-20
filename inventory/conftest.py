import pytest

from inventory.models import Product, StockLevel, Warehouse


@pytest.fixture
def stock():
    product = Product.objects.create(sku="A1", name="Widget")
    warehouse = Warehouse.objects.create(name="Main")
    return StockLevel.objects.create(product=product, warehouse=warehouse, quantity=10)
