from django.contrib.admin.views.decorators import staff_member_required
from django.shortcuts import render

from .config import option
from .forms import DeliveryForm, new_reference
from .models import Delivery
from .pages import is_partial, render_page
from .services import receive_stock

PREFIX_OPTION = "DELIVERY_REFERENCE_PREFIX"


def panel_context(form, result=None):
    recent = Delivery.objects.select_related(
        "stock__product", "stock__warehouse"
    ).order_by("-created_at")[: option("RECENT_DELIVERIES")]
    return {"form": form, "result": result, "recent_deliveries": recent}


@staff_member_required
def receive_new(request):
    result = None

    if request.method == "POST":
        form = DeliveryForm(request.POST)
        if form.is_valid():
            stock = form.cleaned_data["stock"]
            delivery, created = receive_stock(
                user=request.user,
                reference=form.cleaned_data["reference"],
                stock_id=stock.pk,
                quantity=form.cleaned_data["quantity"],
            )
            form = DeliveryForm(initial={"reference": new_reference(PREFIX_OPTION)})
            if created:
                message = (
                    f"Delivery {delivery.reference} received: "
                    f"{delivery.quantity} x {stock.product.name}."
                )
            else:
                message = (
                    f"Delivery {delivery.reference} was already received. "
                    "Stock was not increased again."
                )
            result = {"ok": True, "message": message}
        else:
            result = {"ok": False, "message": "Please fix the highlighted fields."}
    else:
        form = DeliveryForm(initial={"reference": new_reference(PREFIX_OPTION)})

    context = panel_context(form, result)
    # Partial loading: a background form submit gets just the panel back
    if request.method == "POST" and is_partial(request):
        return render(request, "inventory/_delivery_panel.html", context)
    return render_page(request, "inventory/receive_new.html", context, "Receive stock")
