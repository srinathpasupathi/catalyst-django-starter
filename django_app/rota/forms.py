from django import forms
from django.conf import settings
from django.utils.crypto import constant_time_compare
from django.utils.dateformat import format as format_date

MIN_CODE_LENGTH = 16


def as_choices(days):
    return [(day.isoformat(), format_date(day, "l j F")) for day in days]


class ClaimForm(forms.Form):
    day = forms.ChoiceField(label="Day")
    # The column has 100. Check the length here, not in the database.
    name = forms.CharField(label="Your name", max_length=80, widget=forms.TextInput(attrs={"autocomplete": "name"}))
    code = forms.CharField(label="Team code", max_length=200, widget=forms.PasswordInput)

    def __init__(self, days, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["day"].choices = as_choices(days)

    def offer(self, days):
        """Changes the list on the page, not what the form accepts."""
        self.fields["day"].widget.choices = as_choices(days)

    def clean_code(self):
        expected = settings.TEAM_CODE
        # A forgotten or short code closes the form. It never opens it.
        if len(expected) < MIN_CODE_LENGTH or not constant_time_compare(self.cleaned_data["code"], expected):
            raise forms.ValidationError("This is not the team code.")
        return expected
