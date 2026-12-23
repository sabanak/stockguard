from rest_framework import serializers, status
from rest_framework.authentication import TokenAuthentication
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from .models import StockLevel
from .services import InsufficientStock, place_order


class OrderInputSerializer(serializers.Serializer):
    reference = serializers.CharField(max_length=100)
    product_id = serializers.IntegerField()
    warehouse_id = serializers.IntegerField()
    quantity = serializers.IntegerField(min_value=1)


class OrderView(APIView):
    authentication_classes = [TokenAuthentication]
    permission_classes = [IsAuthenticated]

    def post(self, request):
        serializer = OrderInputSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        try:
            order, created = place_order(**serializer.validated_data)
        except StockLevel.DoesNotExist:
            return Response(
                {"detail": "No stock record for this product and warehouse."},
                status=status.HTTP_404_NOT_FOUND,
            )
        except InsufficientStock as exc:
            return Response({"detail": str(exc)}, status=status.HTTP_409_CONFLICT)

        body = {
            "reference": order.reference,
            "product_id": order.product_id,
            "warehouse_id": order.warehouse_id,
            "quantity": order.quantity,
        }
        # 201 for a new order, 200 when the same reference was already processed
        code = status.HTTP_201_CREATED if created else status.HTTP_200_OK
        return Response(body, status=code)
