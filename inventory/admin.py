from django.contrib import admin
from django.db import transaction

from .models import (
    Delivery,
    LowStockAlert,
    Order,
    Product,
    StockLevel,
    StockMovement,
    Warehouse,
)


class ReadOnlyAdmin(admin.ModelAdmin):
    """Records the system creates, which must not be edited by hand."""

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(Order)
class OrderAdmin(ReadOnlyAdmin):
    list_display = (
        "reference",
        "client",
        "product",
        "warehouse",
        "quantity",
        "created_at",
    )
    list_filter = ("warehouse", "created_at")
    search_fields = ("reference", "product__sku", "product__name")


@admin.register(StockMovement)
class StockMovementAdmin(ReadOnlyAdmin):
    list_display = (
        "created_at",
        "stock",
        "change",
        "reason",
        "user",
        "order",
        "delivery",
    )
    list_filter = ("reason", "created_at")


@admin.register(Delivery)
class DeliveryAdmin(ReadOnlyAdmin):
    list_display = ("reference", "stock", "quantity", "received_by", "created_at")
    list_filter = ("created_at",)
    search_fields = ("reference",)


@admin.register(StockLevel)
class StockLevelAdmin(admin.ModelAdmin):
    list_display = ("product", "warehouse", "quantity")

    def save_model(self, request, obj, form, change):
        """Record every manual quantity change as a correction."""
        with transaction.atomic():
            before = (
                StockLevel.objects.select_for_update().get(pk=obj.pk).quantity
                if change
                else 0
            )
            super().save_model(request, obj, form, change)
            difference = obj.quantity - before
            if difference:
                StockMovement.objects.create(
                    stock=obj,
                    change=difference,
                    reason=StockMovement.Reason.CORRECTION,
                    user=request.user,
                )


admin.site.register([Product, Warehouse, LowStockAlert])
