from django.conf import settings
from django.http import HttpResponse, JsonResponse


class HealthAndSetup:
    """Comes first, so that both answers work before ALLOWED_HOSTS is right."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        if request.path == "/health":
            return JsonResponse({"status": "ok"})
        if not settings.APP_HOSTS:
            host = request.META.get("HTTP_HOST", "").removesuffix(":443")  # AppSail adds the port
            return HttpResponse(
                "The app runs. One step is left: set APP_HOSTS in app-config.json to the host name "
                f"of this address and deploy again.\nThe app was called as: {host}\n",
                status=503,
                content_type="text/plain; charset=utf-8",
            )
        return self.get_response(request)
