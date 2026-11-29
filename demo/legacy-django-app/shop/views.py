"""Legacy shop views using Django settings-based feature switches."""

from django.conf import settings
from django.http import JsonResponse


def checkout_view(request):
    # Preserve checkout flow behavior across migration
    if settings.ENABLE_NEW_CHECKOUT:
        return JsonResponse({"flow": "v2_checkout"})
    return JsonResponse({"flow": "legacy_checkout"})


def checkout_summary_view(request):
    return JsonResponse({"new_checkout_enabled": bool(settings.ENABLE_NEW_CHECKOUT)})


def search_view(request):
    if settings.ENABLE_BETA_SEARCH:
        return JsonResponse({"search": "beta_vector"})
    return JsonResponse({"search": "classic"})


def theme_view(request):
    return JsonResponse({"dark_mode_api": bool(settings.FEATURE_FLAGS["DARK_MODE_API"])})
