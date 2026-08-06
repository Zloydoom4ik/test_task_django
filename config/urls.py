"""
URL configuration for config project.

The `urlpatterns` list routes URLs to views. For more information please see:
    https://docs.djangoproject.com/en/5.2/topics/http/urls/
"""
from django.urls import path

from products.views import AvgPriceByCategoryView, ItemListView

urlpatterns = [
    path("api/items", ItemListView.as_view(), name="item-list"),
    path(
        "api/stats/avg-price-by-category",
        AvgPriceByCategoryView.as_view(),
        name="avg-price-by-category",
    ),
]
