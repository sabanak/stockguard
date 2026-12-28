import pytest
from django.urls import reverse

from inventory.alerts import check_low_stock
from inventory.models import StockLevel
from inventory.status import LABELS, LOW, OK


@pytest.mark.django_db
def test_dashboard_requires_staff_login(client):
    response = client.get(reverse("dashboard"))

    assert response.status_code == 302
    assert reverse("admin:login") in response["Location"]


@pytest.mark.django_db
def test_dashboard_shows_low_stock_and_open_alert(staff_client, stock):
    StockLevel.objects.filter(pk=stock.pk).update(quantity=2)
    check_low_stock()

    response = staff_client.get(reverse("dashboard"))

    assert response.status_code == 200
    assert response.context["low_count"] == 1
    assert response.context["healthy_count"] == 0
    assert len(response.context["alerts"]) == 1
    assert LABELS[LOW] in response.content.decode()


@pytest.mark.django_db
def test_dashboard_shows_healthy_stock(staff_client, stock):
    StockLevel.objects.filter(pk=stock.pk).update(quantity=50)

    response = staff_client.get(reverse("dashboard"))

    assert response.status_code == 200
    assert response.context["low_count"] == 0
    assert response.context["healthy_count"] == 1
    assert LABELS[OK] in response.content.decode()


@pytest.mark.django_db
def test_dashboard_chart_data_puts_riskiest_items_first(staff_client, stock):
    StockLevel.objects.filter(pk=stock.pk).update(quantity=4)

    response = staff_client.get(reverse("dashboard"))

    chart_items = response.context["chart_items"]
    assert [item.pk for item in chart_items] == [stock.pk]
    assert response.context["chart_max"] >= 10


@pytest.mark.django_db
def test_dashboard_computes_chart_percentages_in_the_view(staff_client, stock):
    StockLevel.objects.filter(pk=stock.pk).update(quantity=5)

    response = staff_client.get(reverse("dashboard"))

    item = response.context["chart_items"][0]
    assert item.bar_pct == 50
    assert item.mark_pct == 100
    assert response.context["low_pct"] == 100


@pytest.mark.django_db
def test_dashboard_renders_with_no_stock(staff_client):
    response = staff_client.get(reverse("dashboard"))

    assert response.status_code == 200
    assert response.context["chart_items"] == []
    assert response.context["chart_max"] == 0
    assert response.context["low_pct"] == 0
