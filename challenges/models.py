from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models
from django.utils import timezone


class Challenge(models.Model):
    """A step challenge: reach `target_steps` between start_date and end_date."""

    class Status(models.TextChoices):
        UPCOMING = 'upcoming', 'Upcoming'
        ONGOING = 'ongoing', 'Ongoing'
        ENDED = 'ended', 'Ended'

    title = models.CharField(max_length=100)
    description = models.TextField(max_length=1000)
    target_steps = models.PositiveIntegerField(validators=[MinValueValidator(1000), MaxValueValidator(10_000_000)])
    start_date = models.DateField()
    end_date = models.DateField()
    is_active = models.BooleanField(
        'published', default=True, help_text='Unpublished challenges are hidden from members.'
    )
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name='created_challenges'
    )
    participants = models.ManyToManyField(
        settings.AUTH_USER_MODEL, through='ChallengeParticipant', related_name='challenges'
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['start_date', 'title']
        constraints = [
            models.CheckConstraint(condition=models.Q(end_date__gte=models.F('start_date')),
                                   name='challenge_end_after_start'),
            models.CheckConstraint(condition=models.Q(target_steps__gte=1000, target_steps__lte=10_000_000),
                                   name='challenge_target_in_range'),
        ]

    def clean(self):
        if self.start_date and self.end_date and self.end_date < self.start_date:
            raise ValidationError({'end_date': 'End date must be on or after the start date.'})

    @property
    def status(self):
        today = timezone.localdate()
        if today < self.start_date:
            return self.Status.UPCOMING
        if today > self.end_date:
            return self.Status.ENDED
        return self.Status.ONGOING

    @property
    def is_joinable(self):
        return self.is_active and self.status != self.Status.ENDED

    @property
    def duration_days(self):
        return (self.end_date - self.start_date).days + 1

    @property
    def days_left(self):
        return max(0, (self.end_date - timezone.localdate()).days + 1) if self.status != self.Status.UPCOMING else self.duration_days

    def __str__(self):
        return self.title


class ChallengeParticipant(models.Model):
    challenge = models.ForeignKey(Challenge, on_delete=models.CASCADE, related_name='memberships')
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='challenge_memberships')
    joined_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['joined_at']
        constraints = [
            models.UniqueConstraint(fields=['challenge', 'user'], name='join_challenge_once'),
        ]

    def __str__(self):
        return f'{self.user.username} in {self.challenge.title}'
