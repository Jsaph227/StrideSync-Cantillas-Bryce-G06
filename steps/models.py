from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models
from django.utils import timezone

MAX_DAILY_STEPS = 100_000


class StepLog(models.Model):
    """One manual step entry per user per day."""

    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='step_logs')
    date = models.DateField(default=timezone.localdate)
    steps = models.PositiveIntegerField(
        validators=[MinValueValidator(1), MaxValueValidator(MAX_DAILY_STEPS)],
        help_text=f'Between 1 and {MAX_DAILY_STEPS:,} steps.',
    )
    notes = models.CharField(max_length=200, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-date']
        constraints = [
            models.UniqueConstraint(fields=['user', 'date'], name='one_step_log_per_user_per_day'),
            models.CheckConstraint(
                condition=models.Q(steps__gte=1, steps__lte=MAX_DAILY_STEPS),
                name='steplog_steps_in_range',
            ),
        ]
        indexes = [models.Index(fields=['user', 'date'])]

    def clean(self):
        if self.date and self.date > timezone.localdate():
            raise ValidationError({'date': 'You cannot log steps for a future date.'})

    def __str__(self):
        return f'{self.user.username} · {self.date} · {self.steps:,} steps'


class Goal(models.Model):
    """A personal daily or weekly step target. One per period per user."""

    class Period(models.TextChoices):
        DAILY = 'DAILY', 'Daily'
        WEEKLY = 'WEEKLY', 'Weekly'

    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='goals')
    period = models.CharField(max_length=10, choices=Period.choices)
    target_steps = models.PositiveIntegerField(
        validators=[MinValueValidator(100), MaxValueValidator(700_000)],
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['period']
        constraints = [
            models.UniqueConstraint(fields=['user', 'period'], name='one_goal_per_period'),
            models.CheckConstraint(
                condition=models.Q(target_steps__gte=100, target_steps__lte=700_000),
                name='goal_target_in_range',
            ),
            models.CheckConstraint(condition=models.Q(period__in=['DAILY', 'WEEKLY']), name='goal_period_valid'),
        ]

    def __str__(self):
        return f'{self.user.username} · {self.get_period_display()} · {self.target_steps:,}'
