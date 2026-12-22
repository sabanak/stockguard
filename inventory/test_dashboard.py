import pytest

from inventory.alerts import check_low_stock
from inventory.models import StockLevel


@pytest.fixture
def staff_client(client, django_user_model):
    staff = django_user_model.objects.create_user(
        username="staff", password="not-a-real-password", is_staff=True
    )
    client.force_login(staff)
    return client


@pytest.mark.django_db
def test_dashboard_requires_staff_login(client):
    response = client.get("/dashboard/")

    assert response.status_code == 302
    assert "/admin/login/" in response["Location"]


@pytest.mark.django_db
def test_dashboard_shows_low_stock_and_open_alert(staff_client, stock):
    StockLevel.objects.filter(pk=stock.pk).update(quantity=2)
    check_low_stock()

    response = staff_client.get("/dashboard/")

    assert response.status_code == 200
    assert response.context["low_count"] == 1
    assert response.context["healthy_count"] == 0
    assert len(response.context["alerts"]) == 1
    assert "LOW STOCK" in response.content.decode()


@pytest.mark.django_db
def test_dashboard_shows_healthy_stock(staff_client, stock):
    StockLevel.objects.filter(pk=stock.pk).update(quantity=50)

    response = staff_client.get("/dashboard/")

    assert response.status_code == 200
    assert response.context["low_count"] == 0
    assert response.context["healthy_count"] == 1
    assert "HEALTHY" in response.content.decode()


@pytest.mark.django_db
def test_dashboard_chart_data_puts_riskiest_items_first(staff_client, stock):
    StockLevel.objects.filter(pk=stock.pk).update(quantity=4)

    response = staff_client.get("/dashboard/")

    chart_items = response.context["chart_items"]
    assert [item.pk for item in chart_items] == [stock.pk]
    assert response.context["chart_max"] >= 10


@pytest.mark.django_db
def test_dashboard_renders_with_no_stock(staff_client):
    response = staff_client.get("/dashboard/")

    assert response.status_code == 200
    assert response.context["chart_items"] == []
    assert response.context["chart_max"] == 1
