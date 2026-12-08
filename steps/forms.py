from django import forms
from django.utils import timezone

from .models import Goal, StepLog


class StepLogForm(forms.ModelForm):
    class Meta:
        model = StepLog
        fields = ('date', 'steps', 'notes')
        widgets = {
            'date': forms.DateInput(attrs={'type': 'date'}, format='%Y-%m-%d'),
            'steps': forms.NumberInput(attrs={'min': 1, 'max': 100000, 'step': 1}),
            'notes': forms.TextInput(attrs={'placeholder': 'Optional, e.g. "Morning walk around the park"'}),
        }

    def __init__(self, *args, user=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.user = user
        self.fields['date'].widget.attrs['max'] = timezone.localdate().isoformat()
        for field in self.fields.values():
            field.widget.attrs.setdefault('class', 'input')

    def clean_date(self):
        date = self.cleaned_data['date']
        if date > timezone.localdate():
            raise forms.ValidationError('You cannot log steps for a future date.')
        duplicate = StepLog.objects.filter(user=self.user, date=date).exclude(pk=self.instance.pk)
        if duplicate.exists():
            raise forms.ValidationError('You already logged steps for this date. Edit that entry instead.')
        return date

    def save(self, commit=True):
        log = super().save(commit=False)
        log.user = self.user
        if commit:
            log.save()
        return log


class GoalForm(forms.ModelForm):
    class Meta:
        model = Goal
        fields = ('target_steps',)
        labels = {'target_steps': 'Target steps'}
        widgets = {'target_steps': forms.NumberInput(attrs={'class': 'input', 'min': 100, 'step': 100})}


class StepFilterForm(forms.Form):
    """Custom date-range filter for step history (GET form)."""

    start = forms.DateField(required=False, label='From', widget=forms.DateInput(attrs={'type': 'date', 'class': 'input'}))
    end = forms.DateField(required=False, label='To', widget=forms.DateInput(attrs={'type': 'date', 'class': 'input'}))

    def clean(self):
        cleaned = super().clean()
        start, end = cleaned.get('start'), cleaned.get('end')
        today = timezone.localdate()
        if start and start > today:
            self.add_error('start', 'Start date cannot be in the future.')
        if start and end and end < start:
            self.add_error('end', '"To" date must be on or after the "From" date.')
        return cleaned
