from django.contrib.auth.models import AbstractUser
from django.db import models


class User(AbstractUser):
    """StrideSync user. Passwords are hashed by Django's auth system."""

    class Role(models.TextChoices):
        ADMIN = 'ADMIN', 'Admin'
        MEMBER = 'MEMBER', 'Member'

    email = models.EmailField('email address', unique=True)
    role = models.CharField(max_length=10, choices=Role.choices, default=Role.MEMBER)
    contact_number = models.CharField(max_length=20, blank=True)
    bio = models.CharField(max_length=160, blank=True)
    profile_photo = models.ImageField(upload_to='profile_photos/', blank=True, null=True)

    class Meta:
        ordering = ['username']
        constraints = [
            models.CheckConstraint(condition=models.Q(role__in=['ADMIN', 'MEMBER']), name='user_role_valid'),
        ]

    def save(self, *args, **kwargs):
        # Superusers created with `createsuperuser` are always Admins.
        if self.is_superuser:
            self.role = self.Role.ADMIN
        if self.email:
            self.email = self.email.strip().lower()
        super().save(*args, **kwargs)

    @property
    def is_admin_role(self):
        return self.role == self.Role.ADMIN

    @property
    def is_member_role(self):
        return self.role == self.Role.MEMBER

    @property
    def display_name(self):
        return self.get_full_name() or self.username

    @property
    def initials(self):
        parts = [p for p in (self.first_name, self.last_name) if p]
        if parts:
            return ''.join(p[0] for p in parts).upper()
        return self.username[:2].upper()

    def __str__(self):
        return f'{self.username} ({self.get_role_display()})'
