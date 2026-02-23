# users/forms.py

from django import forms
from django.conf import settings
from django.contrib.auth.forms import UserCreationForm, UserChangeForm

from .models import CustomUser, Profile

# --- Choose your CSS classes (override in settings.py if you want) ---
INPUT_CLS     = getattr(settings, "FORM_INPUT_CLASS", "form-control")
TEXTAREA_CLS  = getattr(settings, "FORM_TEXTAREA_CLASS", "form-control")
SELECT_CLS    = getattr(settings, "FORM_SELECT_CLASS", "form-select")
CHECKBOX_CLS  = getattr(settings, "FORM_CHECKBOX_CLASS", "form-check-input")


def _style_widgets(form):
    """Apply CSS classes to all fields’ widgets."""
    for field in form.fields.values():
        w = field.widget
        classes = w.attrs.get("class", "")
        if isinstance(
            w,
            (
                forms.TextInput,
                forms.EmailInput,
                forms.URLInput,
                forms.NumberInput,
                forms.PasswordInput,
                forms.ClearableFileInput,
                forms.DateInput,
                forms.TimeInput,
                forms.DateTimeInput,
            ),
        ):
            add = INPUT_CLS
        elif isinstance(w, forms.Textarea):
            add = TEXTAREA_CLS
            w.attrs.setdefault("rows", 5)
        elif isinstance(w, (forms.Select, forms.SelectMultiple)):
            add = SELECT_CLS
        elif isinstance(w, forms.CheckboxInput):
            add = CHECKBOX_CLS
        else:
            add = INPUT_CLS
        w.attrs["class"] = (classes + " " + add).strip()


# Figure out which fields exist on your CustomUser
_USER_FIELD_NAMES = {f.name for f in CustomUser._meta.get_fields()}
_BASICS = [n for n in ("email", "username", "first_name", "last_name") if n in _USER_FIELD_NAMES]


class CustomUserCreationForm(UserCreationForm):
    class Meta(UserCreationForm.Meta):
        model = CustomUser
        # password1/password2 come from UserCreationForm base
        fields = _BASICS or ["email"]

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        _style_widgets(self)


class CustomUserChangeForm(UserChangeForm):
    class Meta:
        model = CustomUser
        fields = _BASICS or ["email"]

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        # Hide password hash field Django adds
        if "password" in self.fields:
            self.fields["password"].widget = forms.HiddenInput()
        _style_widgets(self)


# ---------------------------------------------------------------------
# Profile forms
# ---------------------------------------------------------------------
class _BaseProfileForm(forms.ModelForm):
    class Meta:
        model = Profile
        exclude = ("user",)

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        # Make all fields optional unless you want to enforce specifics
        for field in self.fields.values():
            field.required = False
        _style_widgets(self)


class EditProfileForm(_BaseProfileForm):
    """Preferred name going forward."""
    pass


# Backwards-compat: provide the old name as a real class
class ProfileForm(EditProfileForm):
    """Alias of EditProfileForm for legacy imports."""
    pass


class PublicProfileForm(_BaseProfileForm):
    """
    Curated public-profile editor:
    - display_name
    - tagline
    - hometown
    - favorite_location
    - profile_picture (ImageField)
    - cover_photo (ImageField)
    - cover_position_x (0–100)
    - cover_position_y (0–100)
    """
    class Meta(_BaseProfileForm.Meta):
        # same model/exclude as base; we'll trim in __init__
        pass

    DESIRED_ORDER = [
        "display_name",
        "tagline",
        "hometown",
        "favorite_location",
        "profile_picture",   # <-- matches your model
        "cover_photo",
        "cover_position_x",
        "cover_position_y",
    ]

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)

        # 1) Only expose the curated subset that actually exists on Profile
        keep = [n for n in self.DESIRED_ORDER if n in self.fields]
        for name in list(self.fields.keys()):
            if name not in keep:
                del self.fields[name]
        self.order_fields(keep)

        # 2) Widgets & UX tweaks
        if "tagline" in self.fields:
            self.fields["tagline"].widget = forms.Textarea(
                attrs={"rows": 3, "placeholder": "Short line about you (≈100 chars)"}
            )
            self.fields["tagline"].help_text = "This appears on your public profile hero."

        if "display_name" in self.fields:
            self.fields["display_name"].widget.attrs.setdefault("placeholder", "e.g., Alex Rivera")

        if "hometown" in self.fields:
            self.fields["hometown"].widget.attrs.setdefault("placeholder", "Your hometown")

        if "favorite_location" in self.fields:
            self.fields["favorite_location"].widget.attrs.setdefault("placeholder", "City/region you love most")

        # Image inputs
        for img in ("profile_picture", "cover_photo"):
            if img in self.fields:
                self.fields[img].widget = forms.ClearableFileInput(attrs={"accept": "image/*"})
                self.fields[img].help_text = "JPEG/PNG recommended."
                self.fields[img].required = False

        # Cover crop controls
        for k in ("cover_position_x", "cover_position_y"):
            if k in self.fields:
                self.fields[k].widget = forms.NumberInput(attrs={"min": 0, "max": 100, "step": 1})
                self.fields[k].help_text = "0–100 (percentage)."
                self.fields[k].required = False

        _style_widgets(self)

    # Validation for cover crop (only if fields exist on model)
    def clean_cover_position_x(self):
        val = self.cleaned_data.get("cover_position_x")
        if val is None:
            return val
        return max(0, min(100, int(val)))

    def clean_cover_position_y(self):
        val = self.cleaned_data.get("cover_position_y")
        if val is None:
            return val
        return max(0, min(100, int(val)))


# ---------------------------------------------------------------------
# Messaging preferences form (crew-only / no-one)
# ---------------------------------------------------------------------
class MessagingPrefsForm(forms.ModelForm):
    class Meta:
        model = Profile
        fields = ["messaging_policy"]
        widgets = {
            "messaging_policy": forms.Select(attrs={"class": INPUT_CLS}),
        }
        labels = {"messaging_policy": "Who can message you?"}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        _style_widgets(self)


__all__ = [
    "CustomUserCreationForm",
    "CustomUserChangeForm",
    "EditProfileForm",
    "ProfileForm",
    "PublicProfileForm",
    "MessagingPrefsForm",
]