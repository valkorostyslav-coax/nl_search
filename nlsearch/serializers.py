from rest_framework import serializers


class LocationSerializer(serializers.Serializer):
    lat = serializers.FloatField(min_value=-90, max_value=90)
    lng = serializers.FloatField(min_value=-180, max_value=180)


class NLSearchSerializer(serializers.Serializer):
    """Body: a new ``query``, or a clarification ``state`` and answer."""

    query = serializers.CharField(required=False, allow_blank=True, max_length=2000)
    location = LocationSerializer(required=False, allow_null=True)
    state = serializers.CharField(required=False, allow_blank=True)
    option_id = serializers.CharField(required=False, allow_blank=True, max_length=10)
    answer = serializers.CharField(required=False, allow_blank=True, max_length=500)
