from rest_framework import generics
from rest_framework.response import Response
from rest_framework.views import APIView

from .filters import ItemFilter
from .models import Item
from .serializers import ItemSerializer
from .stats import get_avg_price_by_category


class ItemListView(generics.ListAPIView):
    queryset = Item.objects.all()
    serializer_class = ItemSerializer
    filterset_class = ItemFilter


class AvgPriceByCategoryView(APIView):
    def get(self, request):
        return Response(get_avg_price_by_category())
