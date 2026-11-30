from django.http import HttpRequest, HttpResponse
from django.shortcuts import render
from django.views.decorators.csrf import ensure_csrf_cookie
from rest_framework.decorators import api_view
from rest_framework.request import Request
from rest_framework.response import Response

from .contract import contract_as_json
from .exceptions import BadRequest
from .pipeline import SearchRequest, run
from .serializers import NLSearchSerializer


@ensure_csrf_cookie
def index(request: HttpRequest) -> HttpResponse:
    return render(request, "nlsearch/index.html")


@api_view(["POST"])
def nl_search(request: Request) -> Response:
    """Translate a query or clarification answer and run the search."""
    serializer = NLSearchSerializer(data=request.data)
    serializer.is_valid(raise_exception=True)
    data = serializer.validated_data
    location = data.get("location")
    try:
        result = run(
            SearchRequest(
                query=data.get("query", ""),
                location=(location["lat"], location["lng"]) if location else None,
                state=data.get("state") or None,
                option_id=data.get("option_id") or None,
                answer=data.get("answer") or None,
            )
        )
    except BadRequest as exc:
        return Response({"detail": str(exc)}, status=400)
    return Response(result)


@api_view(["GET"])
def contract(_request: Request) -> Response:
    return Response(contract_as_json())
