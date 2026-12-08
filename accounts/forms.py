import re

from django import forms
from django.contrib.auth import get_user_model
from django.contrib.auth.forms import AuthenticationForm, PasswordChangeForm, UserCreationForm

User = get_user_model()

PHONE_RE = re.compile(r'^\+?[0-9][0-9\s\-]{6,18}$')
MAX_PHOTO_MB = 2


def _style(fields):
    for field in fields.values():
        css = 'input'
        if isinstance(field.widget, forms.CheckboxInput):
            css = 'checkbox'
        field.widget.attrs.setdefault('class', css)


class RegistrationForm(UserCreationForm):
    first_name = forms.CharField(max_length=150, required=True)
    last_name = forms.CharField(max_length=150, required=True)
    email = forms.EmailField(required=True, help_text='We will never share your email.')

    class Meta:
        model = User
        fields = ('first_name', 'last_name', 'username', 'email')

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        _style(self.fields)
        self.fields['username'].help_text = 'Letters, digits and @/./+/-/_ only.'
        self.fields['password2'].label = 'Confirm password'

    def clean_username(self):
        username = self.cleaned_data['username'].strip()
        if User.objects.filter(username__iexact=username).exists():
            raise forms.ValidationError('That username is already taken.')
        return username

    def clean_email(self):
        email = self.cleaned_data['email'].strip().lower()
        if User.objects.filter(email__iexact=email).exists():
            raise forms.ValidationError('An account with this email already exists.')
        return email

    def save(self, commit=True):
        user = super().save(commit=False)
        user.email = self.cleaned_data['email']
        user.role = User.Role.MEMBER  # Public sign-up always creates Members.
        if commit:
            user.save()
        return user


class LoginForm(AuthenticationForm):
    username = forms.CharField(label='Username or email', max_length=254)

    error_messages = {
        'invalid_login': 'Invalid username/email or password. Please try again.',
        'inactive': 'This account has been deactivated. Please contact an admin.',
    }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        _style(self.fields)
        self.fields['username'].widget.attrs['autofocus'] = True


class ProfileForm(forms.ModelForm):
    class Meta:
        model = User
        fields = ('first_name', 'last_name', 'email', 'contact_number', 'bio', 'profile_photo')
        widgets = {
            'profile_photo': forms.ClearableFileInput(attrs={'accept': 'image/*'}),
        }
        labels = {'bio': 'Short bio'}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        _style(self.fields)
        self.fields['first_name'].required = True
        self.fields['last_name'].required = True
        self.fields['email'].required = True

    def clean_email(self):
        email = self.cleaned_data['email'].strip().lower()
        if User.objects.filter(email__iexact=email).exclude(pk=self.instance.pk).exists():
            raise forms.ValidationError('Another account already uses this email.')
        return email

    def clean_contact_number(self):
        number = self.cleaned_data.get('contact_number', '').strip()
        if number and not PHONE_RE.match(number):
            raise forms.ValidationError('Enter a valid contact number, e.g. 09171234567 or +63 917 123 4567.')
        return number

    def clean_profile_photo(self):
        photo = self.cleaned_data.get('profile_photo')
        if photo and hasattr(photo, 'size') and photo.size > MAX_PHOTO_MB * 1024 * 1024:
            raise forms.ValidationError(f'Photo must be {MAX_PHOTO_MB} MB or smaller.')
        return photo


class StyledPasswordChangeForm(PasswordChangeForm):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        _style(self.fields)
