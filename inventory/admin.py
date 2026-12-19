from django.contrib import admin

from .models import Order, Product, StockLevel, StockMovement, Warehouse

for model in (Product, Warehouse, StockLevel, Order, StockMovement):
    admin.site.register(model)
