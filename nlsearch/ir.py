from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

ResourceName = Literal["properties", "bookings"]


class _Model(BaseModel):
    model_config = ConfigDict(extra="ignore")


class Evidence(_Model):
    field: str
    text: str


class DateExpr(_Model):
    preset: str | None = None
    month: int | None = None
    year: int | None = None
    start: str | None = None
    end: str | None = None

    @property
    def is_absolute(self) -> bool:
        """Absolute dates are valid only on the day of translation."""
        return bool(self.start or self.end or self.year)


class SearchMeta(_Model):
    interpretation: str = ""
    confidence: float = 0.5
    alternative_reading: bool = False
    unmapped_terms: list[str] = Field(default_factory=list)
    evidence: list[Evidence] = Field(default_factory=list)


class PropertySearch(SearchMeta):
    city: str | None = None
    property_types: list[str] = Field(default_factory=list)
    price_min: float | None = None
    price_max: float | None = None
    price_level: str | None = None
    bedrooms_min: int | None = None
    bedrooms_max: int | None = None
    guests: int | None = None
    amenities: list[str] = Field(default_factory=list)
    min_rating: float | None = None
    instant_book: bool | None = None
    near_me: bool = False
    radius_km: float | None = None
    dates: DateExpr | None = None
    sort: str | None = None


class BookingSearch(SearchMeta):
    statuses: list[str] = Field(default_factory=list)
    dates: DateExpr | None = None
    city: str | None = None
    property_types: list[str] = Field(default_factory=list)
    total_min: float | None = None
    total_max: float | None = None
    guests_min: int | None = None
    guest_name: str | None = None
    sort: str | None = None


SEARCH_MODELS: dict[str, type[PropertySearch] | type[BookingSearch]] = {
    "properties": PropertySearch,
    "bookings": BookingSearch,
}
TOOL_TO_RESOURCE: dict[str, ResourceName] = {
    "search_properties": "properties",
    "search_bookings": "bookings",
}


class SearchCall(_Model):
    resource: ResourceName
    args: PropertySearch | BookingSearch

    @classmethod
    def from_tool(cls, tool_name: str, payload: dict) -> SearchCall:
        resource = TOOL_TO_RESOURCE[tool_name]
        return cls(resource=resource, args=SEARCH_MODELS[resource].model_validate(payload))

    def to_json(self) -> dict:
        return {"resource": self.resource, "args": self.args.model_dump(mode="json")}

    @classmethod
    def from_json(cls, data: dict) -> SearchCall:
        resource = data["resource"]
        return cls(resource=resource, args=SEARCH_MODELS[resource].model_validate(data["args"]))


class ClarifyCall(_Model):
    reason: str = "ambiguous"
    question: str
    options: list[str] = Field(default_factory=list)


class CannotTranslate(_Model):
    reason: str = "out_of_scope"
    explanation: str = ""
    suggested_resource: str | None = None


class Translation(_Model):
    """Everything the LLM said about one query, shape-checked."""

    searches: list[SearchCall] = Field(default_factory=list)
    clarification: ClarifyCall | None = None
    rejection: CannotTranslate | None = None

    @property
    def is_date_dependent(self) -> bool:
        return any(s.args.dates is not None and s.args.dates.is_absolute for s in self.searches)

    def to_json(self) -> dict:
        return {
            "searches": [s.to_json() for s in self.searches],
            "clarification": self.clarification.model_dump() if self.clarification else None,
            "rejection": self.rejection.model_dump() if self.rejection else None,
        }

    @classmethod
    def from_json(cls, data: dict) -> Translation:
        clarification, rejection = data.get("clarification"), data.get("rejection")
        return cls(
            searches=[SearchCall.from_json(s) for s in data.get("searches", [])],
            clarification=ClarifyCall.model_validate(clarification) if clarification else None,
            rejection=CannotTranslate.model_validate(rejection) if rejection else None,
        )
