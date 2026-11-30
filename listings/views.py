from rest_framework import viewsets

from .filters import BookingFilter, PropertyFilter
from .models import Booking, Property
from .serializers import BookingSerializer, PropertySerializer


class PropertyViewSet(viewsets.ReadOnlyModelViewSet):
    """Rentable properties, filtered by ``PropertyFilter``."""

    queryset = Property.objects.prefetch_related("amenities")
    serializer_class = PropertySerializer
    filterset_class = PropertyFilter


class BookingViewSet(viewsets.ReadOnlyModelViewSet):
    """Bookings across all properties (back-office view)."""

    queryset = Booking.objects.select_related("property")
    serializer_class = BookingSerializer
    filterset_class = BookingFilter
