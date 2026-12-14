from django import forms
from django.contrib.auth import get_user_model

from .models import Comment, Post

User = get_user_model()


class PostForm(forms.ModelForm):
    class Meta:
        model = Post
        # Автор проставляется автоматически в контроллере, поэтому
        # исключаем только его. Все остальные поля (включая is_published
        # и pub_date) доступны автору; created_at — нередактируемое поле
        # модели, поэтому в форму не попадёт.
        exclude = ('author',)
        widgets = {
            'pub_date': forms.DateTimeInput(
                attrs={'type': 'datetime-local'},
                format='%Y-%m-%dT%H:%M',
            ),
            'title': forms.TextInput(),
            'text': forms.Textarea(),
            'location': forms.Select(),
            'category': forms.Select(),
        }


class CommentForm(forms.ModelForm):
    class Meta:
        model = Comment
        fields = ('text',)
        widgets = {
            'text': forms.Textarea(),
        }


class ProfileForm(forms.ModelForm):
    class Meta:
        model = User
        fields = ('first_name', 'last_name', 'username', 'email')
