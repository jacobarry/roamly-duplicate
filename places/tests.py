# places/tests.py
from django.test import TestCase
from django.urls import reverse
from django.contrib.auth import get_user_model

from places.models import Place, PlaceBusinessProfile, PlaceManager

User = get_user_model()


class PlacesSmokeTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(email="u1@test.com", password="pass12345")

        self.place = Place.objects.create(
            name="Test Place",
            slug="test-place",
            source="manual",
            external_id="manual:test-place",
            lat=33.0,
            lon=-84.0,
            city="Atlanta",
            state="GA",
            country="USA",
        )

        self.business = PlaceBusinessProfile.objects.create(
            place=self.place,
            tier="pro",
            is_verified=True,
            display_title="Test Place Pro",
            short_description="Short",
            long_description="Long description",
        )

    def test_place_detail_anonymous_loads(self):
        url = reverse("places:detail", kwargs={"slug": self.place.slug})
        r = self.client.get(url)
        self.assertEqual(r.status_code, 200)

    def test_place_detail_logged_in_loads(self):
        self.client.force_login(self.user)
        url = reverse("places:detail", kwargs={"slug": self.place.slug})
        r = self.client.get(url)
        self.assertEqual(r.status_code, 200)

    def test_business_dashboard_requires_login(self):
        url = reverse("places:business_dashboard", kwargs={"slug": self.place.slug})
        r = self.client.get(url)
        self.assertIn(r.status_code, (302, 301))  # redirect to login

    def test_business_dashboard_requires_manager(self):
        self.client.force_login(self.user)
        url = reverse("places:business_dashboard", kwargs={"slug": self.place.slug})
        r = self.client.get(url)
        self.assertEqual(r.status_code, 404)  # view raises Http404 for non-managers

    def test_business_dashboard_manager_ok(self):
        PlaceManager.objects.create(place=self.place, user=self.user)
        self.client.force_login(self.user)
        url = reverse("places:business_dashboard", kwargs={"slug": self.place.slug})
        r = self.client.get(url)
        self.assertEqual(r.status_code, 200)

    def test_business_edit_manager_ok(self):
        PlaceManager.objects.create(place=self.place, user=self.user)
        self.client.force_login(self.user)
        url = reverse("places:business_edit", kwargs={"slug": self.place.slug})
        r = self.client.get(url)
        self.assertEqual(r.status_code, 200)