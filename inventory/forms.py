import uuid

from django import forms

from .config import option
from .models import Order, StockLevel


def new_reference():
    """A unique order reference, created when the form is first shown."""
    token = uuid.uuid4().hex[: option("REFERENCE_LENGTH")].upper()
    return f"{option('REFERENCE_PREFIX')}-{token}"


class StockChoiceField(forms.ModelChoiceField):
    def label_from_instance(self, obj):
        return (
            f"{obj.product.sku} - {obj.product.name} in {obj.warehouse.name} "
            f"({obj.quantity} in stock)"
        )


class OrderForm(forms.Form):
    stock = StockChoiceField(
        queryset=StockLevel.objects.none(),
        label="Product and warehouse",
        empty_label="Choose a product",
    )
    quantity = forms.IntegerField(min_value=1, initial=1)
    reference = forms.CharField(
        max_length=Order._meta.get_field("reference").max_length,
        widget=forms.HiddenInput,
    )

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["stock"].queryset = StockLevel.objects.select_related(
            "product", "warehouse"
        ).order_by("product__sku", "warehouse__name")
