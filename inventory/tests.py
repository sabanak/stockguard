import pytest
from django.db import IntegrityError, transaction

from inventory.models import Product, StockLevel, Warehouse


@pytest.mark.django_db
def test_one_stock_level_per_product_and_warehouse():
    product = Product.objects.create(sku="A1", name="Widget")
    warehouse = Warehouse.objects.create(name="Main")
    StockLevel.objects.create(product=product, warehouse=warehouse, quantity=5)

    with pytest.raises(IntegrityError), transaction.atomic():
        StockLevel.objects.create(product=product, warehouse=warehouse, quantity=1)
