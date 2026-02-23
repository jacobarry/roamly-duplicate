from django import forms
from .models import Tip

class TipForm(forms.ModelForm):
    class Meta:
        model = Tip
        fields = ['title', 'location', 'content']
        widgets = {
            'title': forms.TextInput(attrs={'class': 'w-full border rounded-md p-2'}),
            'location': forms.TextInput(attrs={'class': 'w-full border rounded-md p-2', 'placeholder': 'City, Country'}),
            'content': forms.Textarea(attrs={'class': 'w-full border rounded-md p-2', 'rows': 6}),
        }