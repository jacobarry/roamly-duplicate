from django.contrib import admin
from django import forms
from .models import Trip

class TripAdminForm(forms.ModelForm):
    INTEREST_CHOICES = [
        ("Food", "Food"),
        ("Adventure", "Adventure"),
        ("Nature", "Nature"),
        ("History", "History"),
        ("Culture", "Culture"),
        ("Relaxation", "Relaxation"),
        ("Shopping", "Shopping"),
        ("Nightlife", "Nightlife"),
    ]

    interests = forms.MultipleChoiceField(
        choices=INTEREST_CHOICES,
        widget=forms.CheckboxSelectMultiple,
        required=False
    )

    class Meta:
        model = Trip
        fields = '__all__'

    def clean_interests(self):
        return self.cleaned_data['interests']

@admin.register(Trip)
class TripAdmin(admin.ModelAdmin):
    form = TripAdminForm
    list_display = ('title', 'destination', 'user', 'start_date', 'end_date')
    search_fields = ('title', 'destination', 'user__email')
