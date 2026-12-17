from django import forms
from django.contrib.auth.forms import UserCreationForm

from .models import ClaimApplication, Item, Report, TradeOrder, User


class UserRegisterForm(UserCreationForm):
    class Meta(UserCreationForm.Meta):
        model = User
        fields = ("username", "campus", "phone", "password1", "password2")
        widgets = {
            "username": forms.TextInput(attrs={"class": "form-control"}),
            "campus": forms.Select(attrs={"class": "form-control"}),
            "phone": forms.TextInput(attrs={"class": "form-control"}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["password1"].widget.attrs["class"] = "form-control"
        self.fields["password2"].widget.attrs["class"] = "form-control"


class ItemForm(forms.ModelForm):
    class Meta:
        model = Item
        fields = [
            "kind",
            "title",
            "description",
            "category",
            "campus",
            "location",
            "event_time",
            "price",
            "image",
            "contact",
        ]
        widgets = {
            "kind": forms.Select(attrs={"class": "form-control"}),
            "title": forms.TextInput(attrs={"class": "form-control", "maxlength": 100}),
            "description": forms.Textarea(attrs={"class": "form-control", "rows": 5}),
            "category": forms.Select(attrs={"class": "form-control"}),
            "campus": forms.Select(attrs={"class": "form-control"}),
            "location": forms.TextInput(attrs={"class": "form-control"}),
            "event_time": forms.DateTimeInput(
                attrs={"class": "form-control", "type": "datetime-local"}
            ),
            "price": forms.NumberInput(
                attrs={"class": "form-control", "min": "0", "step": "0.01"}
            ),
            "image": forms.ClearableFileInput(attrs={"class": "form-control"}),
            "contact": forms.TextInput(attrs={"class": "form-control"}),
        }

    def clean(self):
        cleaned = super().clean()
        kind = cleaned.get("kind")
        price = cleaned.get("price")
        event_time = cleaned.get("event_time")

        if kind == Item.Kind.SALE:
            if price is None or price <= 0:
                self.add_error("price", "二手商品必须填写大于 0 的价格。")
        else:
            cleaned["price"] = None
            if not event_time:
                self.add_error("event_time", "请填写丢失或拾取时间。")
        return cleaned


class ClaimForm(forms.ModelForm):
    class Meta:
        model = ClaimApplication
        fields = ["message", "contact"]
        widgets = {
            "message": forms.Textarea(attrs={"class": "form-control", "rows": 4}),
            "contact": forms.TextInput(attrs={"class": "form-control"}),
        }


class OrderForm(forms.ModelForm):
    class Meta:
        model = TradeOrder
        fields = ["contact", "address", "remark"]
        widgets = {
            "contact": forms.TextInput(attrs={"class": "form-control"}),
            "address": forms.TextInput(attrs={"class": "form-control"}),
            "remark": forms.Textarea(attrs={"class": "form-control", "rows": 3}),
        }


class ReportForm(forms.ModelForm):
    class Meta:
        model = Report
        fields = ["reason", "description"]
        widgets = {
            "reason": forms.Select(attrs={"class": "form-control"}),
            "description": forms.Textarea(attrs={"class": "form-control", "rows": 4}),
        }


class ModerationForm(forms.Form):
    action = forms.ChoiceField(
        choices=[
            ("reject", "驳回举报"),
            ("remove", "下架帖子"),
            ("ban", "封禁发布用户"),
            ("remove_ban", "下架并封禁"),
        ],
        widget=forms.Select(attrs={"class": "form-control"}),
    )
    note = forms.CharField(
        required=False,
        max_length=200,
        widget=forms.Textarea(attrs={"class": "form-control", "rows": 3}),
        label="处理备注",
    )
