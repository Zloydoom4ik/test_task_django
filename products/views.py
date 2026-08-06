from rest_framework import generics

from .filters import ItemFilter
from .models import Item
from .serializers import ItemSerializer


class ItemListView(generics.ListAPIView):
    queryset = Item.objects.all()
    serializer_class = ItemSerializer
    filterset_class = ItemFilter