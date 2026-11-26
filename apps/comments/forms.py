from django import forms
from .models import Comment


class CommentForm(forms.ModelForm):
    email = forms.EmailField(required=False, label="Email (optional)")

    class Meta:
        model = Comment
        fields = ["name", "email", "body"]
        widgets = {"body": forms.Textarea(attrs={"rows": 4})}
