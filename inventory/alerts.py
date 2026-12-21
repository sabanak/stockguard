from django.db.models import F
from django.utils import timezone

from .models import LowStockAlert, StockLevel


def check_low_stock():
    """Open an alert for every low stock level and resolve recovered ones.

    A stock level is low when its quantity is at or below the product's
    reorder level. Returns (opened, resolved).
    """
    low = list(StockLevel.objects.filter(quantity__lte=F("product__reorder_level")))
    low_ids = [stock.pk for stock in low]

    already_open = set(
        LowStockAlert.objects.filter(
            resolved_at__isnull=True, stock_id__in=low_ids
        ).values_list("stock_id", flat=True)
    )
    new_alerts = [
        LowStockAlert(stock=stock, quantity_at_alert=stock.quantity)
        for stock in low
        if stock.pk not in already_open
    ]
    # ignore_conflicts: two overlapping runs cannot create a second open alert
    LowStockAlert.objects.bulk_create(new_alerts, ignore_conflicts=True)

    resolved = (
        LowStockAlert.objects.filter(resolved_at__isnull=True)
        .exclude(stock_id__in=low_ids)
        .update(resolved_at=timezone.now())
    )
    return len(new_alerts), resolved
