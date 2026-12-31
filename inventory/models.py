from django.conf import settings
from django.db import models
from django.db.models import Q


class Product(models.Model):
    sku = models.CharField(max_length=50, unique=True)
    name = models.CharField(max_length=200)
    reorder_level = models.PositiveIntegerField(default=10)

    def __str__(self):
        return f"{self.sku} - {self.name}"


class Warehouse(models.Model):
    name = models.CharField(max_length=100, unique=True)

    def __str__(self):
        return self.name


class StockLevel(models.Model):
    product = models.ForeignKey(Product, on_delete=models.PROTECT)
    warehouse = models.ForeignKey(Warehouse, on_delete=models.PROTECT)
    quantity = models.PositiveIntegerField(default=0)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["product", "warehouse"], name="unique_product_warehouse"
            )
        ]

    def __str__(self):
        return f"{self.product.sku} @ {self.warehouse}: {self.quantity}"


class Delivery(models.Model):
    received_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    reference = models.CharField(max_length=100)
    stock = models.ForeignKey(StockLevel, on_delete=models.PROTECT)
    quantity = models.PositiveIntegerField()
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["received_by", "reference"],
                name="unique_delivery_reference_per_user",
            ),
            models.CheckConstraint(
                condition=Q(quantity__gt=0), name="delivery_quantity_positive"
            ),
        ]


class Order(models.Model):
    client = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.PROTECT
    )
    reference = models.CharField(max_length=100)
    product = models.ForeignKey(Product, on_delete=models.PROTECT)
    warehouse = models.ForeignKey(Warehouse, on_delete=models.PROTECT)
    quantity = models.PositiveIntegerField()
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["client", "reference"], name="unique_reference_per_client"
            ),
            models.CheckConstraint(
                condition=Q(quantity__gt=0), name="order_quantity_positive"
            ),
        ]


class StockMovement(models.Model):
    class Reason(models.TextChoices):
        SALE = "sale", "Sale"
        CORRECTION = "correction", "Correction"
        DELIVERY = "delivery", "Delivery"

    delivery = models.ForeignKey(
        "Delivery", null=True, blank=True, on_delete=models.PROTECT
    )

    stock = models.ForeignKey(StockLevel, on_delete=models.PROTECT)
    change = models.IntegerField()  # positive = added, negative = removed
    reason = models.CharField(max_length=20, choices=Reason.choices)
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.PROTECT
    )
    order = models.ForeignKey(Order, null=True, blank=True, on_delete=models.PROTECT)
    created_at = models.DateTimeField(auto_now_add=True)


class LowStockAlert(models.Model):
    stock = models.ForeignKey(StockLevel, on_delete=models.PROTECT)
    quantity_at_alert = models.PositiveIntegerField()
    created_at = models.DateTimeField(auto_now_add=True)
    resolved_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["stock"],
                condition=Q(resolved_at__isnull=True),
                name="one_open_alert_per_stock",
            )
        ]
