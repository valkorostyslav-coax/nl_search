from django.urls import path

from . import views

urlpatterns = [
    path("", views.index, name="index"),
    path("api/nl-search/", views.nl_search, name="nl-search"),
    path("api/nl-search/contract/", views.contract, name="nl-contract"),
]
