from django import forms
from django.utils import timezone
from .models import Post


class PostForm(forms.ModelForm):
    class Meta:
        model = Post
        fields = ["title", "excerpt", "body", "featured_image", "category", "tags", "status", "published_at"]
        widgets = {
            "excerpt": forms.Textarea(attrs={"rows": 2}),
            "published_at": forms.DateTimeInput(attrs={"type": "datetime-local"}, format="%Y-%m-%dT%H:%M"),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["published_at"].input_formats = ["%Y-%m-%dT%H:%M", "%Y-%m-%d %H:%M:%S"]

    def clean(self):
        cleaned_data = super().clean()
        if (
            cleaned_data.get("status") == Post.Status.PUBLISHED
            and cleaned_data.get("published_at")
            and cleaned_data["published_at"] > timezone.now()
        ):
            self.add_error("status", "Choose Scheduled for a future publication time.")
        return cleaned_data
