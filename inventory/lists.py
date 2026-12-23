from django.contrib.admin.views.decorators import staff_member_required
from django.db.models import Sum
from django.utils import timezone

from .models import Order, Product, StockLevel
from .pages import render_page

ORDER_LIMIT = 100


def cell(text, sub=None, badge=None):
    return {"text": text, "sub": sub, "badge": badge}


def data_page(
    request, *, title, heading, subheading, card_title, headers, rows, empty, admin_url
):
    context = {
        "heading": heading,
        "subheading": subheading,
        "card_title": card_title,
        "headers": headers,
        "rows": rows,
        "empty": empty,
        "admin_url": admin_url,
    }
    return render_page(request, "inventory/data_page.html", context, title)


@staff_member_required
def products(request):
    items = Product.objects.annotate(total=Sum("stocklevel__quantity")).order_by("sku")
    rows = [
        [cell(p.name, sub=p.sku), cell(p.total or 0), cell(p.reorder_level)]
        for p in items
    ]
    return data_page(
        request,
        title="Products - StockGuard",
        heading="Products",
        subheading="Everything you sell, with the total across all warehouses.",
        card_title="All products",
        headers=["Product", "Total in stock", "Reorder level"],
        rows=rows,
        empty="No products yet. Add one in the admin.",
        admin_url="/admin/inventory/product/",
    )


@staff_member_required
def stock_levels(request):
    items = StockLevel.objects.select_related("product", "warehouse").order_by(
        "product__sku", "warehouse__name"
    )
    rows = []
    for s in items:
        low = s.quantity <= s.product.reorder_level
        status = cell("LOW STOCK" if low else "HEALTHY", badge="low" if low else "ok")
        rows.append(
            [
                cell(s.product.name, sub=s.product.sku),
                cell(s.warehouse.name),
                cell(s.quantity),
                cell(s.product.reorder_level),
                status,
            ]
        )
    return data_page(
        request,
        title="Stock levels - StockGuard",
        heading="Stock levels",
        subheading="How many of each product are in each warehouse.",
        card_title="All stock levels",
        headers=["Product", "Warehouse", "Available qty", "Reorder level", "Status"],
        rows=rows,
        empty="No stock levels yet. Add one in the admin.",
        admin_url="/admin/inventory/stocklevel/",
    )


@staff_member_required
def orders(request):
    items = Order.objects.select_related("product", "warehouse").order_by(
        "-created_at"
    )[:ORDER_LIMIT]
    rows = [
        [
            cell(o.reference),
            cell(o.product.name, sub=o.product.sku),
            cell(o.warehouse.name),
            cell(o.quantity),
            cell(timezone.localtime(o.created_at).strftime("%d %b, %H:%M")),
        ]
        for o in items
    ]
    return data_page(
        request,
        title="Orders - StockGuard",
        heading="Orders",
        subheading=f"The latest {ORDER_LIMIT} orders, newest first.",
        card_title="Recent orders",
        headers=["Reference", "Product", "Warehouse", "Quantity", "Placed"],
        rows=rows,
        empty="No orders yet. Place one from New order.",
        admin_url="/admin/inventory/order/",
    )
