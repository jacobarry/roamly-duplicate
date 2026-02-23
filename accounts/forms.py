# accounts/forms.py
from django import forms
from .models import LoyaltyMembership

class LoyaltyMembershipForm(forms.ModelForm):
    class Meta:
        model = LoyaltyMembership
        fields = [
            'program_name',
            'membership_id',
            'status',
            'points_balance',
            'joined_date',
        ]
        widgets = {
            'joined_date': forms.DateInput(attrs={'type': 'date'}),
        }
