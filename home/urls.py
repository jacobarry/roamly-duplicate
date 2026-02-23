# home/urls.py
from django.urls import path
from . import views

app_name = "home"

urlpatterns = [
    # Waitlist is the default public landing
    path("", views.waitlist_landing, name="waitlist_landing"),
    path("thanks/", views.waitlist_thanks, name="waitlist_thanks"),

    # Full homepage (still available, just not default)
    path("app/", views.home_view, name="home"),

    # About
    path("about/", views.about_roamly, name="about_roamly"),

    # FAQs
    path("faq/", views.faqs, name="faqs"),

    # Contact
    path("contact/", views.contact_view, name="contact"),

    # Privacy / Terms
    path("privacy/", views.privacy_policy, name="privacy_policy"),
    path("terms/", views.terms_conditions, name="terms_conditions"),

    # Neutrality & Ads
    path("neutrality/", views.neutrality_ads, name="neutrality_ads"),

    # User Profile Page
    path("profile/", views.user_profile, name="user_profile"),

    # Business Page
    path("business/", views.business_landing, name="business_landing"),
]