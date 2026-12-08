from datetime import timedelta

from django.db import migrations
from django.utils import timezone

PREDEFINED = [
    {
        'title': '10K a Day Week',
        'description': 'Average 10,000 steps a day for one week. A classic starter challenge.',
        'target_steps': 70_000,
        'days': 7,
    },
    {
        'title': '100K in 14 Days',
        'description': 'Walk 100,000 steps in two weeks. Mix short walks and longer weekend strolls.',
        'target_steps': 100_000,
        'days': 14,
    },
    {
        'title': 'Month of Motion',
        'description': 'Reach 250,000 steps in 30 days and build a habit that sticks.',
        'target_steps': 250_000,
        'days': 30,
    },
]


def create_challenges(apps, schema_editor):
    Challenge = apps.get_model('challenges', 'Challenge')
    start = timezone.localdate()
    for item in PREDEFINED:
        Challenge.objects.get_or_create(
            title=item['title'],
            defaults={
                'description': item['description'],
                'target_steps': item['target_steps'],
                'start_date': start,
                'end_date': start + timedelta(days=item['days'] - 1),
                'is_active': True,
            },
        )


def remove_challenges(apps, schema_editor):
    Challenge = apps.get_model('challenges', 'Challenge')
    Challenge.objects.filter(title__in=[c['title'] for c in PREDEFINED]).delete()


class Migration(migrations.Migration):

    dependencies = [
        ('challenges', '0001_initial'),
    ]

    operations = [
        migrations.RunPython(create_challenges, remove_challenges),
    ]
