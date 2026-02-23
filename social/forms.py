# social/forms.py
from django import forms
from django.core.exceptions import ValidationError
from django.contrib.auth import get_user_model

from users.models import Profile
from .models import Message

User = get_user_model()


class ComposeMessageForm(forms.Form):
    to = forms.CharField(
        label="To",
        help_text="Type a name, @slug, or email.",
        widget=forms.TextInput(
            attrs={
                "placeholder": "Start typing a name, @slug, or email…",
                "autocomplete": "off",
                "data-role": "to-typeahead",
            }
        ),
    )
    subject = forms.CharField(
        required=False,
        widget=forms.TextInput(attrs={"placeholder": "Subject"}),
    )
    body = forms.CharField(
        widget=forms.Textarea(attrs={"rows": 6, "placeholder": "Write your message…"})
    )

    def clean_to(self):
        raw = (self.cleaned_data.get("to") or "").strip()

        # Allow user id as "#123"
        if raw.startswith("#") and raw[1:].isdigit():
            try:
                return User.objects.get(pk=int(raw[1:]))
            except User.DoesNotExist:
                raise ValidationError("Recipient not found.")

        # Allow @slug
        if raw.startswith("@"):
            slug = raw[1:]
            try:
                prof = Profile.objects.select_related("user").get(public_slug__iexact=slug)
                return prof.user
            except Profile.DoesNotExist:
                raise ValidationError("No profile found for that slug.")

        # Try slug directly
        try:
            prof = Profile.objects.select_related("user").get(public_slug__iexact=raw)
            return prof.user
        except Profile.DoesNotExist:
            pass

        # Try email
        try:
            return User.objects.get(email__iexact=raw)
        except User.DoesNotExist:
            pass

        # As a last resort, allow exact display_name match (only if unique)
        qs = Profile.objects.select_related("user").filter(display_name__iexact=raw)
        if qs.count() == 1:
            return qs.first().user

        raise ValidationError("Couldn’t resolve recipient. Use @slug or email.")

    def clean_body(self):
        body = (self.cleaned_data.get("body") or "").strip()
        if not body:
            raise ValidationError("Message body can’t be empty.")
        return body


class ReplyMessageForm(forms.ModelForm):
    class Meta:
        model = Message
        fields = ["body"]
        widgets = {
            "body": forms.Textarea(
                attrs={"rows": 5, "class": "w-full rounded-lg border px-3 py-2"}
            )
        }

    def clean_body(self):
        body = (self.cleaned_data.get("body") or "").strip()
        if not body:
            raise ValidationError("Reply can’t be empty.")
        return body