from django.contrib import admin
from django.contrib.auth.admin import UserAdmin

from .models import User


@admin.register(User)
class StrideUserAdmin(UserAdmin):
    list_display = ('username', 'email', 'first_name', 'last_name', 'role', 'is_active', 'date_joined')
    list_filter = ('role', 'is_active', 'is_staff')
    search_fields = ('username', 'email', 'first_name', 'last_name')
    fieldsets = UserAdmin.fieldsets + (
        ('StrideSync', {'fields': ('role', 'contact_number', 'bio', 'profile_photo')}),
    )
    add_fieldsets = UserAdmin.add_fieldsets + (
        ('StrideSync', {'fields': ('email', 'role')}),
    )
