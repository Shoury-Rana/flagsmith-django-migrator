from django.urls import path

from shop import views

urlpatterns = [
    path("checkout/", views.checkout_view, name="checkout"),
    path("checkout/summary/", views.checkout_summary_view, name="checkout-summary"),
    path("search/", views.search_view, name="search"),
    path("theme/", views.theme_view, name="theme"),
]
