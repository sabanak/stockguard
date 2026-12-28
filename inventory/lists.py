from django.contrib.admin.views.decorators import staff_member_required
from django.db.models import Sum
from django.urls import reverse
from django.utils import timezone
from django.utils.formats import date_format

from .config import option
from .models import Order, Product, StockLevel
from .pages import render_page
from .status import LABELS, stock_status


def cell(text, sub=None, badge=None):
    return {"text": text, "sub": sub, "badge": badge}


def local_dt(value):
    return date_format(timezone.localtime(value), "SHORT_DATETIME_FORMAT")


def data_page(
    request,
    *,
    name,
    heading,
    subheading,
    card_title,
    headers,
    rows,
    empty,
    admin_route,
):
    context = {
        "heading": heading,
        "subheading": subheading,
        "card_title": card_title,
        "headers": headers,
        "rows": rows,
        "empty": empty,
        "admin_url": reverse(admin_route),
        "refresh_seconds": option("LIST_REFRESH_SECONDS"),
    }
    return render_page(request, "inventory/data_page.html", context, name)


@staff_member_required
def products(request):
    items = Product.objects.annotate(total=Sum("stocklevel__quantity")).order_by("sku")
    rows = [
        [cell(p.name, sub=p.sku), cell(p.total or 0), cell(p.reorder_level)]
        for p in items
    ]
    return data_page(
        request,
        name="Products",
        heading="Products",
        subheading="Everything you sell, with the total across all warehouses.",
        card_title="All products",
        headers=["Product", "Total in stock", "Reorder level"],
        rows=rows,
        empty="No products yet. Add one in the admin.",
        admin_route="admin:inventory_product_changelist",
    )


@staff_member_required
def stock_levels(request):
    items = StockLevel.objects.select_related("product", "warehouse").order_by(
        "product__sku", "warehouse__name"
    )
    rows = []
    for s in items:
        status = stock_status(s)
        rows.append(
            [
                cell(s.product.name, sub=s.product.sku),
                cell(s.warehouse.name),
                cell(s.quantity),
                cell(s.product.reorder_level),
                cell(LABELS[status], badge=status),
            ]
        )
    return data_page(
        request,
        name="Stock levels",
        heading="Stock levels",
        subheading="How many of each product are in each warehouse.",
        card_title="All stock levels",
        headers=["Product", "Warehouse", "Available qty", "Reorder level", "Status"],
        rows=rows,
        empty="No stock levels yet. Add one in the admin.",
        admin_route="admin:inventory_stocklevel_changelist",
    )


@staff_member_required
def orders(request):
    limit = option("ORDER_LIST_LIMIT")
    items = Order.objects.select_related("product", "warehouse").order_by(
        "-created_at"
    )[:limit]
    rows = [
        [
            cell(o.reference),
            cell(o.product.name, sub=o.product.sku),
            cell(o.warehouse.name),
            cell(o.quantity),
            cell(local_dt(o.created_at)),
        ]
        for o in items
    ]
    return data_page(
        request,
        name="Orders",
        heading="Orders",
        subheading=f"The latest {limit} orders, newest first.",
        card_title="Recent orders",
        headers=["Reference", "Product", "Warehouse", "Quantity", "Placed"],
        rows=rows,
        empty="No orders yet. Place one from New order.",
        admin_route="admin:inventory_order_changelist",
    )
