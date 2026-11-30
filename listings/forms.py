from django import forms
from django.utils import timezone

from .constants import MAX_STAY_NIGHTS


class PropertyFilterForm(forms.Form):
    def clean(self):
        data = super().clean()
        _check_range(self, data, "min_price", "max_price")
        _check_range(self, data, "min_bedrooms", "max_bedrooms")

        geo = [data.get(k) is not None for k in ("lat", "lng", "radius_km")]
        if any(geo) and not all(geo):
            raise forms.ValidationError("lat, lng and radius_km must be provided together.")
        if data.get("ordering") == "distance" and data.get("lat") is None:
            self.add_error("ordering", "ordering=distance requires lat/lng/radius_km.")

        start, end = data.get("available_from"), data.get("available_to")
        if bool(start) != bool(end):
            raise forms.ValidationError("available_from and available_to must be provided together.")
        if start and end:
            if start < timezone.localdate():
                self.add_error("available_from", "available_from cannot be in the past.")
            if end <= start:
                self.add_error("available_to", "available_to must be after available_from.")
            elif (end - start).days > MAX_STAY_NIGHTS:
                self.add_error("available_to", f"Stay cannot exceed {MAX_STAY_NIGHTS} nights.")
        return data


class BookingFilterForm(forms.Form):
    def clean(self):
        data = super().clean()
        _check_range(self, data, "min_total", "max_total")
        _check_range(self, data, "check_in_from", "check_in_to")
        return data


def _check_range(form: forms.Form, data: dict, low: str, high: str) -> None:
    lo, hi = data.get(low), data.get(high)
    if lo is not None and hi is not None and lo > hi:
        form.add_error(high, f"{high} must be greater than or equal to {low}.")
