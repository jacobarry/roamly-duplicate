from django import forms
from .models import GuideComment

class GuideCommentForm(forms.ModelForm):
    class Meta:
        model = GuideComment
        fields = ['text']
        widgets = {
            'text': forms.Textarea(attrs={
                'rows': 3,
                'class': 'w-full p-2 border rounded',
                'placeholder': 'Share a tip or suggestion...'
            })
        }
