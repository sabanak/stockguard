from django.contrib import admin

from .models import LowStockAlert, Order, Product, StockLevel, StockMovement, Warehouse

for model in (Product, Warehouse, StockLevel, Order, StockMovement, LowStockAlert):
    admin.site.register(model)
