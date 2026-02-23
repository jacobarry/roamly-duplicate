from django import forms
from .models import ContactMessage, WaitlistUser


CONTACT_SUBJECT_CHOICES = [
    ("TRAVELER_SUPPORT", "Traveler support"),
    ("BUSINESS_CLAIM", "Business: claim / verify my page"),
    ("REPORT_ISSUE", "Report an issue"),
    ("PARTNERSHIP_PRESS", "Partnership / press"),
    ("FEEDBACK", "Product feedback / suggestion"),
]


class ContactForm(forms.ModelForm):
    # Override the model field with a dropdown (still saves as text into the model)
    subject = forms.ChoiceField(
        choices=CONTACT_SUBJECT_CHOICES,
        required=True,
        widget=forms.Select(attrs={
            "class": "w-full rounded-lg border border-slate-300 px-3 py-2 focus:outline-none focus:ring-2 focus:ring-teal-500 focus:border-teal-500"
        }),
    )

    class Meta:
        model = ContactMessage
        fields = ["name", "email", "subject", "message"]
        widgets = {
            "name": forms.TextInput(attrs={
                "class": "w-full rounded-lg border border-slate-300 px-3 py-2 focus:outline-none focus:ring-2 focus:ring-teal-500 focus:border-teal-500"
            }),
            "email": forms.EmailInput(attrs={
                "class": "w-full rounded-lg border border-slate-300 px-3 py-2 focus:outline-none focus:ring-2 focus:ring-teal-500 focus:border-teal-500"
            }),
            "message": forms.Textarea(attrs={
                "class": "w-full rounded-lg border border-slate-300 px-3 py-2 h-32 focus:outline-none focus:ring-2 focus:ring-teal-500 focus:border-teal-500",
                "rows": 6,
            }),
        }

    def clean_subject(self):
        """
        Store a human-friendly label in the DB (instead of the internal key),
        so your admin list reads nicely.
        """
        key = self.cleaned_data["subject"]
        label = dict(CONTACT_SUBJECT_CHOICES).get(key, key)
        return label


class WaitlistSignupForm(forms.ModelForm):
    class Meta:
        model = WaitlistUser
        fields = ["email", "first_name", "how_did_you_hear"]

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)

        self.fields["email"].widget.attrs.update({
            "placeholder": "Email",
            "class": "w-full rounded-lg border border-slate-300 px-3 py-2 text-sm",
        })
        self.fields["first_name"].widget.attrs.update({
            "placeholder": "First name",
            "class": "w-full rounded-lg border border-slate-300 px-3 py-2 text-sm",
        })
        self.fields["how_did_you_hear"].widget.attrs.update({
            "placeholder": "How did you hear about Roamly? (optional)",
            "class": "w-full rounded-lg border border-slate-300 px-3 py-2 text-sm",
        })