import math

import django_filters as df
from django.db.models import F, FloatField, QuerySet
from django.db.models.functions import Power, Sqrt

from .choices import BLOCKING_STATUSES, AmenityCode, BookingStatus, PropertyType
from .constants import BOOKING_ORDERING, KM_PER_DEG, PROPERTY_ORDERING
from .forms import BookingFilterForm, PropertyFilterForm
from .models import Booking, Property


class ChoiceInFilter(df.BaseInFilter, df.ChoiceFilter):
    """Comma-separated enum values: ``?status=pending,confirmed``."""


def _noop(queryset, _name, _value):
    return queryset


class PropertyFilter(df.FilterSet):
    city = df.CharFilter(field_name="city", lookup_expr="iexact", max_length=64)
    property_type = ChoiceInFilter(field_name="property_type", lookup_expr="in", choices=PropertyType.choices)
    min_price = df.NumberFilter(field_name="price_per_night", lookup_expr="gte", min_value=0, max_value=200_000)
    max_price = df.NumberFilter(field_name="price_per_night", lookup_expr="lte", min_value=0, max_value=200_000)
    min_bedrooms = df.NumberFilter(field_name="bedrooms", lookup_expr="gte", min_value=0, max_value=10)
    max_bedrooms = df.NumberFilter(field_name="bedrooms", lookup_expr="lte", min_value=0, max_value=10)
    guests = df.NumberFilter(field_name="max_guests", lookup_expr="gte", min_value=1, max_value=20)
    amenities = ChoiceInFilter(method="filter_amenities", choices=AmenityCode.choices)
    min_rating = df.NumberFilter(field_name="rating", lookup_expr="gte", min_value=0, max_value=5)
    instant_book = df.BooleanFilter(field_name="instant_book")
    lat = df.NumberFilter(method=_noop, min_value=-90, max_value=90)
    lng = df.NumberFilter(method=_noop, min_value=-180, max_value=180)
    radius_km = df.NumberFilter(method=_noop, min_value=0.5, max_value=300)
    available_from = df.DateFilter(method=_noop)
    available_to = df.DateFilter(method=_noop)
    ordering = df.ChoiceFilter(method=_noop, choices=[(k, k) for k in PROPERTY_ORDERING])

    class Meta:
        model = Property
        fields: list[str] = []
        form = PropertyFilterForm

    def filter_amenities(self, queryset, _name, value):
        for code in value:  # "all of" semantics
            queryset = queryset.filter(amenities__code=code)
        return queryset

    def filter_queryset(self, queryset: QuerySet) -> QuerySet:
        queryset = super().filter_queryset(queryset)
        data = self.form.cleaned_data

        if data.get("lat") is not None:
            lat, lng, radius = float(data["lat"]), float(data["lng"]), float(data["radius_km"])
            lng_scale = math.cos(math.radians(lat))  # equirectangular approximation
            queryset = queryset.annotate(
                distance_km=Sqrt(
                    Power((F("lat") - lat) * KM_PER_DEG, 2) + Power((F("lng") - lng) * KM_PER_DEG * lng_scale, 2),
                    output_field=FloatField(),
                )
            ).filter(distance_km__lte=radius)

        start, end = data.get("available_from"), data.get("available_to")
        if start and end:
            busy = Booking.objects.filter(status__in=BLOCKING_STATUSES, check_in__lt=end, check_out__gt=start).values(
                "property_id"
            )
            queryset = queryset.exclude(id__in=busy)

        ordering = data.get("ordering") or ("distance" if data.get("lat") is not None else "-rating")
        return queryset.order_by(*PROPERTY_ORDERING[ordering]).distinct()


class BookingFilter(df.FilterSet):
    status = ChoiceInFilter(field_name="status", lookup_expr="in", choices=BookingStatus.choices)
    check_in_from = df.DateFilter(field_name="check_in", lookup_expr="gte")
    check_in_to = df.DateFilter(field_name="check_in", lookup_expr="lte")
    city = df.CharFilter(field_name="property__city", lookup_expr="iexact", max_length=64)
    property_type = ChoiceInFilter(field_name="property__property_type", lookup_expr="in", choices=PropertyType.choices)
    min_total = df.NumberFilter(field_name="total_price", lookup_expr="gte", min_value=0, max_value=5_000_000)
    max_total = df.NumberFilter(field_name="total_price", lookup_expr="lte", min_value=0, max_value=5_000_000)
    min_guests = df.NumberFilter(field_name="guests", lookup_expr="gte", min_value=1, max_value=20)
    guest_name = df.CharFilter(field_name="guest_name", lookup_expr="icontains", max_length=120)
    property = df.NumberFilter(field_name="property_id", min_value=1)
    ordering = df.ChoiceFilter(method=_noop, choices=[(k, k) for k in BOOKING_ORDERING])

    class Meta:
        model = Booking
        fields: list[str] = []
        form = BookingFilterForm

    def filter_queryset(self, queryset: QuerySet) -> QuerySet:
        queryset = super().filter_queryset(queryset)
        ordering = self.form.cleaned_data.get("ordering") or "-check_in"
        return queryset.order_by(*BOOKING_ORDERING[ordering])
