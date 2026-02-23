# places/forms.py
from __future__ import annotations

from django import forms

from .models import PlaceBusinessProfile, PlaceClaimRequest


class PlaceClaimRequestForm(forms.ModelForm):
    class Meta:
        model = PlaceClaimRequest
        fields = [
            "business_name",
            "contact_email",
            "contact_phone",
            "role",
            "method",
            "website_url",
            "document",
        ]
        widgets = {
            "business_name": forms.TextInput(
                attrs={"class": "w-full rounded-xl border border-slate-300 px-3 py-2"}
            ),
            "contact_email": forms.EmailInput(
                attrs={"class": "w-full rounded-xl border border-slate-300 px-3 py-2"}
            ),
            "contact_phone": forms.TextInput(
                attrs={"class": "w-full rounded-xl border border-slate-300 px-3 py-2"}
            ),
            "role": forms.TextInput(
                attrs={"class": "w-full rounded-xl border border-slate-300 px-3 py-2"}
            ),
            "method": forms.Select(
                attrs={"class": "w-full rounded-xl border border-slate-300 px-3 py-2"}
            ),
            "website_url": forms.URLInput(
                attrs={
                    "class": "w-full rounded-xl border border-slate-300 px-3 py-2",
                    "placeholder": "https://example.com",
                }
            ),
            "document": forms.ClearableFileInput(
                attrs={"class": "w-full rounded-xl border border-slate-300 px-3 py-2"}
            ),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)

        # Conditionally required based on method
        if "website_url" in self.fields:
            self.fields["website_url"].required = False
        if "document" in self.fields:
            self.fields["document"].required = False

    def clean(self):
        cleaned = super().clean()

        method = cleaned.get("method") or PlaceClaimRequest.Method.DOCUMENT
        website_url = (cleaned.get("website_url") or "").strip()
        document = cleaned.get("document")

        if method == PlaceClaimRequest.Method.WEBSITE:
            if not website_url:
                self.add_error("website_url", "Website URL is required for website verification.")
            cleaned["document"] = None

        elif method == PlaceClaimRequest.Method.DOCUMENT:
            if not document:
                self.add_error("document", "Please upload one document for verification.")
            cleaned["website_url"] = ""

        return cleaned


class PlaceBusinessProfileForm(forms.ModelForm):
    class Meta:
        model = PlaceBusinessProfile
        fields = [
            "display_title",
            "short_description",
            "long_description",
            "website_url",
            "booking_url",
            "phone",
            "email",
            "cta_text",
            "cta_url",
            "hero_image",
            "logo_image",
        ]
        widgets = {
            "display_title": forms.TextInput(
                attrs={"class": "w-full rounded-xl border border-slate-300 px-3 py-2"}
            ),
            "short_description": forms.TextInput(
                attrs={
                    "class": "w-full rounded-xl border border-slate-300 px-3 py-2",
                    "maxlength": "220",
                    "placeholder": "A short, punchy description (max 220 chars).",
                }
            ),
            "long_description": forms.Textarea(
                attrs={"class": "w-full rounded-xl border border-slate-300 px-3 py-2", "rows": 6}
            ),
            "website_url": forms.URLInput(
                attrs={
                    "class": "w-full rounded-xl border border-slate-300 px-3 py-2",
                    "placeholder": "https://…",
                }
            ),
            "booking_url": forms.URLInput(
                attrs={
                    "class": "w-full rounded-xl border border-slate-300 px-3 py-2",
                    "placeholder": "https://…",
                }
            ),
            "phone": forms.TextInput(
                attrs={"class": "w-full rounded-xl border border-slate-300 px-3 py-2"}
            ),
            "email": forms.EmailInput(
                attrs={"class": "w-full rounded-xl border border-slate-300 px-3 py-2"}
            ),
            "cta_text": forms.TextInput(
                attrs={
                    "class": "w-full rounded-xl border border-slate-300 px-3 py-2",
                    "maxlength": "40",
                    "placeholder": "Book now",
                }
            ),
            "cta_url": forms.URLInput(
                attrs={
                    "class": "w-full rounded-xl border border-slate-300 px-3 py-2",
                    "placeholder": "https://…",
                }
            ),
            "hero_image": forms.ClearableFileInput(
                attrs={"class": "w-full rounded-xl border border-slate-300 px-3 py-2"}
            ),
            "logo_image": forms.ClearableFileInput(
                attrs={"class": "w-full rounded-xl border border-slate-300 px-3 py-2"}
            ),
        }

    def clean(self):
        cleaned = super().clean()
        cta_text = (cleaned.get("cta_text") or "").strip()
        cta_url = (cleaned.get("cta_url") or "").strip()

        # If they set one CTA field, require the other
        if cta_text and not cta_url:
            self.add_error("cta_url", "Please add a URL for your CTA button.")
        if cta_url and not cta_text:
            self.add_error("cta_text", "Please add button text for your CTA.")

        return cleaned