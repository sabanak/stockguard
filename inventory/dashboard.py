from django.contrib.admin.views.decorators import staff_member_required

from .config import option
from .models import LowStockAlert, StockLevel
from .pages import render_page
from .status import LABELS, LOW, percent, stock_status


@staff_member_required
def dashboard(request):
    stock_levels = list(
        StockLevel.objects.select_related("product", "warehouse").order_by(
            "product__sku", "warehouse__name"
        )
    )
    for item in stock_levels:
        item.status = stock_status(item)
        item.status_label = LABELS[item.status]

    alerts = (
        LowStockAlert.objects.filter(resolved_at__isnull=True)
        .select_related("stock__product", "stock__warehouse")
        .order_by("-created_at")
    )

    low_count = sum(item.status == LOW for item in stock_levels)

    # Bar chart: the stock lines with the smallest margin above their reorder
    # level come first, so the risky items are always visible.
    chart_items = sorted(
        stock_levels, key=lambda item: item.quantity - item.product.reorder_level
    )[: option("CHART_ROWS")]
    chart_max = max(
        [item.quantity for item in chart_items]
        + [item.product.reorder_level for item in chart_items],
        default=0,
    )
    for item in chart_items:
        item.bar_pct = percent(item.quantity, chart_max)
        item.mark_pct = percent(item.product.reorder_level, chart_max)

    context = {
        "stock_levels": stock_levels,
        "alerts": alerts,
        "low_count": low_count,
        "healthy_count": len(stock_levels) - low_count,
        "low_pct": percent(low_count, len(stock_levels)),
        "chart_items": chart_items,
        "chart_max": chart_max,
        "refresh_seconds": option("DASHBOARD_REFRESH_SECONDS"),
    }
    return render_page(request, "inventory/dashboard.html", context, "Dashboard")
