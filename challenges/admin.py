from django.contrib import admin

from .models import Challenge, ChallengeParticipant


class ParticipantInline(admin.TabularInline):
    model = ChallengeParticipant
    extra = 0
    readonly_fields = ('joined_at',)
    autocomplete_fields = ('user',)


@admin.register(Challenge)
class ChallengeAdmin(admin.ModelAdmin):
    list_display = ('title', 'target_steps', 'start_date', 'end_date', 'is_active', 'created_by')
    list_select_related = ('created_by',)
    list_filter = ('is_active',)
    search_fields = ('title',)
    inlines = [ParticipantInline]
