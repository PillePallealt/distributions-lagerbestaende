from django import forms
from django.contrib.auth.forms import AuthenticationForm
from django.forms import inlineformset_factory

from .models import Partner, Product, ReportingPeriod, Submission, SubmissionItem


class PartnerLoginForm(AuthenticationForm):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["username"].label = "E-Mail oder Benutzername"
        self.fields["password"].label = "Passwort"


class SubmissionItemForm(forms.ModelForm):
    class Meta:
        model = SubmissionItem
        fields = ["product", "batch", "location", "quantity", "unit"]
        widgets = {
            "batch": forms.TextInput(attrs={"class": "form-control"}),
            "location": forms.TextInput(attrs={"class": "form-control"}),
            "quantity": forms.NumberInput(
                attrs={"class": "form-control", "min": "0.001", "step": "0.001"}
            ),
            "unit": forms.TextInput(attrs={"class": "form-control"}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["product"].queryset = Product.objects.filter(active=True)
        self.fields["product"].widget.attrs["class"] = "form-control"
        self.fields["unit"].required = False

    def clean(self):
        cleaned_data = super().clean()
        product = cleaned_data.get("product")
        if product and not cleaned_data.get("unit"):
            cleaned_data["unit"] = product.unit
        return cleaned_data


SubmissionItemFormSet = inlineformset_factory(
    Submission,
    SubmissionItem,
    form=SubmissionItemForm,
    extra=5,
    can_delete=True,
    max_num=200,
    validate_max=True,
)


class ExportFilterForm(forms.Form):
    period = forms.ModelChoiceField(
        queryset=ReportingPeriod.objects.all(),
        required=False,
        label="Quartal",
        empty_label="Alle Quartale",
    )
    partner = forms.ModelChoiceField(
        queryset=Partner.objects.all(),
        required=False,
        label="Distributionspartner",
        empty_label="Alle Partner",
    )
