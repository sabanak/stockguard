from django.contrib.admin.views.decorators import staff_member_required
from django.shortcuts import render

from .models import LowStockAlert, StockLevel


@staff_member_required
def dashboard(request):
    stock_levels = list(
        StockLevel.objects.select_related("product", "warehouse").order_by(
            "product__sku", "warehouse__name"
        )
    )
    for item in stock_levels:
        item.is_low = item.quantity <= item.product.reorder_level

    alerts = (
        LowStockAlert.objects.filter(resolved_at__isnull=True)
        .select_related("stock__product", "stock__warehouse")
        .order_by("-created_at")
    )

    context = {
        "stock_levels": stock_levels,
        "alerts": alerts,
        "low_count": sum(item.is_low for item in stock_levels),
    }
    return render(request, "inventory/dashboard.html", context)
