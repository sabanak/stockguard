from django.contrib.admin.views.decorators import staff_member_required

from .models import LowStockAlert, StockLevel
from .pages import render_page

CHART_ROWS = 8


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

    low_count = sum(item.is_low for item in stock_levels)

    # Bar chart: the stock lines with the smallest margin above their
    # reorder level come first, so the risky items are always visible.
    chart_items = sorted(
        stock_levels, key=lambda item: item.quantity - item.product.reorder_level
    )[:CHART_ROWS]
    chart_max = max(
        [1]
        + [item.quantity for item in chart_items]
        + [item.product.reorder_level for item in chart_items]
    )

    context = {
        "stock_levels": stock_levels,
        "alerts": alerts,
        "low_count": low_count,
        "healthy_count": len(stock_levels) - low_count,
        "chart_items": chart_items,
        "chart_max": chart_max,
    }
    return render_page(
        request, "inventory/dashboard.html", context, "Dashboard - StockGuard"
    )
