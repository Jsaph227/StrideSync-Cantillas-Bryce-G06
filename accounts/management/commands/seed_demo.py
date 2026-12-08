"""
Create demo accounts and sample step data for presentations.

    python manage.py seed_demo
    python manage.py seed_demo --password "MyDemoPass123"

Creates one admin (demo_admin) and five members (demo_member1..5) with
30 days of step logs, goals, and challenge memberships. Safe to run again:
existing demo users are reused and their logs are refreshed.
"""

import random
from datetime import timedelta

from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand
from django.db import transaction
from django.utils import timezone

from challenges.models import Challenge, ChallengeParticipant
from steps.models import Goal, StepLog

User = get_user_model()

MEMBERS = [
    ('demo_member1', 'Andrea', 'Reyes', 11000),
    ('demo_member2', 'Paolo', 'Santos', 9000),
    ('demo_member3', 'Kim', 'Villanueva', 7500),
    ('demo_member4', 'Miguel', 'Torres', 6000),
    ('demo_member5', 'Bea', 'Garcia', 4500),
]


class Command(BaseCommand):
    help = 'Create demo admin/member accounts with sample step data.'

    def add_arguments(self, parser):
        parser.add_argument('--password', default='StrideDemo123!', help='Password for all demo accounts.')

    @transaction.atomic
    def handle(self, *args, **options):
        password = options['password']
        rng = random.Random(42)
        today = timezone.localdate()

        admin, _ = User.objects.get_or_create(
            username='demo_admin',
            defaults={'email': 'demo_admin@stridesync.local', 'first_name': 'Demo', 'last_name': 'Admin'},
        )
        admin.role = User.Role.ADMIN
        admin.set_password(password)
        admin.save()

        challenges = list(Challenge.objects.filter(is_active=True, end_date__gte=today))

        for index, (username, first, last, average) in enumerate(MEMBERS):
            user, _ = User.objects.get_or_create(
                username=username,
                defaults={'email': f'{username}@stridesync.local', 'first_name': first, 'last_name': last},
            )
            user.role = User.Role.MEMBER
            user.set_password(password)
            user.save()

            StepLog.objects.filter(user=user).delete()
            StepLog.objects.bulk_create([
                StepLog(user=user, date=today - timedelta(days=d),
                        steps=max(500, int(rng.gauss(average, average * 0.25))))
                for d in range(30) if rng.random() > 0.1
            ])
            Goal.objects.update_or_create(user=user, period=Goal.Period.DAILY, defaults={'target_steps': 8000})
            Goal.objects.update_or_create(user=user, period=Goal.Period.WEEKLY, defaults={'target_steps': 56000})
            for challenge in challenges[: 3 - index % 3]:
                ChallengeParticipant.objects.get_or_create(user=user, challenge=challenge)

        self.stdout.write(self.style.SUCCESS(
            f'Demo data ready. Log in as demo_admin or demo_member1..5 with password: {password}'
        ))
