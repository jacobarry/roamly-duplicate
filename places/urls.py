# places/urls.py
from django.urls import path
from . import views

app_name = "places"

urlpatterns = [
    # APIs used by JS
    path("api/autocomplete", views.autocomplete, name="autocomplete"),
    path("api/resolve", views.resolve, name="resolve"),

    # Claim flow
    path("<slug:slug>/claim/", views.claim_place, name="claim"),

    # Business (managers + staff)
    path("<slug:slug>/business/", views.business_dashboard, name="business_dashboard"),
    path("<slug:slug>/business/edit/", views.business_edit, name="business_edit"),

    # Trust / quality
    path("<slug:slug>/report/", views.report_issue, name="report_issue"),

    # Human-facing place page
    path("<slug:slug>/business/", views.business_dashboard, name="business_dashboard"),
    path("<slug:slug>/business/edit/", views.business_edit, name="business_edit"),
    path("<slug:slug>/", views.place_detail, name="detail"),

    path("<slug:slug>/verify/request/", views.request_verification, name="request_verification"),
    path("<slug:slug>/verify/approve/", views.approve_verification, name="approve_verification"),
]