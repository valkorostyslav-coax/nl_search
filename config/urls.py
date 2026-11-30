from django.urls import include, path

urlpatterns = [
    path("api/", include("listings.urls")),
    path("", include("nlsearch.urls")),
]
