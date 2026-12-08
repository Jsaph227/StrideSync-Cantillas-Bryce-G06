"""Challenge progress and leaderboard queries."""

from django.contrib.auth import get_user_model
from django.db.models import IntegerField, Q, Sum, Value
from django.db.models.functions import Coalesce

from steps import services as step_services

User = get_user_model()


def challenge_window(challenge, day=None):
    """Dates that count toward a challenge: start_date up to today (or end_date)."""
    day = day or step_services.today()
    return challenge.start_date, min(challenge.end_date, day)


def challenge_progress(challenge, user, day=None):
    start, end = challenge_window(challenge, day)
    return step_services.progress(step_services.steps_between(user, start, end), challenge.target_steps)


def _ranked(rows):
    """Add a `rank` attribute; ties share the same rank (1, 2, 2, 4...)."""
    rank, previous = 0, None
    for index, row in enumerate(rows, start=1):
        if row.total != previous:
            rank, previous = index, row.total
        row.rank = rank
    return rows


def leaderboard(start, end, users=None, limit=None, include_zero=False):
    """Members ranked by total steps between start and end (inclusive)."""
    users = users if users is not None else User.objects.filter(role=User.Role.MEMBER, is_active=True)
    qs = users.annotate(
        total=Coalesce(
            Sum('step_logs__steps', filter=Q(step_logs__date__range=(start, end))),
            Value(0), output_field=IntegerField(),
        )
    )
    if not include_zero:
        qs = qs.filter(total__gt=0)
    qs = qs.order_by('-total', 'username')
    if limit:
        qs = qs[:limit]
    return _ranked(list(qs))


def challenge_leaderboard(challenge, day=None):
    start, end = challenge_window(challenge, day)
    users = User.objects.filter(challenge_memberships__challenge=challenge, is_active=True)
    rows = leaderboard(start, end, users=users, include_zero=True)
    for row in rows:
        row.progress = step_services.progress(row.total, challenge.target_steps)
    return rows


def rank_of(user, rows):
    for row in rows:
        if row.pk == user.pk:
            return row.rank
    return None
