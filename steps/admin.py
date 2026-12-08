from django.contrib import admin

from .models import Goal, StepLog


@admin.register(StepLog)
class StepLogAdmin(admin.ModelAdmin):
    list_display = ('user', 'date', 'steps', 'notes')
    list_select_related = ('user',)
    list_filter = ('date',)
    search_fields = ('user__username', 'notes')
    date_hierarchy = 'date'


@admin.register(Goal)
class GoalAdmin(admin.ModelAdmin):
    list_display = ('user', 'period', 'target_steps', 'updated_at')
    list_select_related = ('user',)
    list_filter = ('period',)
