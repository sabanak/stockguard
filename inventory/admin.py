from django.contrib import admin
from .models import Product, Warehouse, StockLevel, Order, StockMovement

for model in (Product, Warehouse, StockLevel, Order, StockMovement):
    admin.site.register(model)
