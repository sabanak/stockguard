from django.contrib.admin.views.decorators import staff_member_required
from django.shortcuts import render

from .config import option
from .forms import OrderForm, new_reference
from .models import Order
from .pages import is_partial, render_page
from .services import InsufficientStock, place_order


def panel_context(form, result=None):
    recent = Order.objects.select_related("product", "warehouse").order_by(
        "-created_at"
    )[: option("RECENT_ORDERS")]
    return {"form": form, "result": result, "recent_orders": recent}


@staff_member_required
def order_new(request):
    result = None

    if request.method == "POST":
        form = OrderForm(request.POST)
        if form.is_valid():
            stock = form.cleaned_data["stock"]
            try:
                order, created = place_order(
                    client=request.user,
                    reference=form.cleaned_data["reference"],
                    product_id=stock.product_id,
                    warehouse_id=stock.warehouse_id,
                    quantity=form.cleaned_data["quantity"],
                )
            except InsufficientStock as exc:
                # Keep the bound form, and its reference, so the user can retry
                result = {"ok": False, "message": f"Not enough stock ({exc})."}
            else:
                form = OrderForm(initial={"reference": new_reference()})
                if created:
                    result = {
                        "ok": True,
                        "message": (
                            f"Order {order.reference} placed: "
                            f"{order.quantity} x {order.product.name}."
                        ),
                    }
                else:
                    result = {
                        "ok": True,
                        "message": (
                            f"Order {order.reference} was already placed. "
                            "Stock was not reduced again."
                        ),
                    }
        else:
            result = {"ok": False, "message": "Please fix the highlighted fields."}
    else:
        form = OrderForm(initial={"reference": new_reference()})

    context = panel_context(form, result)
    # Partial loading: a background form submit gets just the panel back
    if request.method == "POST" and is_partial(request):
        return render(request, "inventory/_order_panel.html", context)
    return render_page(request, "inventory/order_new.html", context, "New order")
