"""Step totals and progress calculations shared by dashboards, goals and challenges."""

from datetime import timedelta

from django.db.models import Sum
from django.utils import timezone

from .models import Goal, StepLog


def today():
    return timezone.localdate()


def week_range(day=None):
    """Monday–Sunday week containing `day`."""
    day = day or today()
    start = day - timedelta(days=day.weekday())
    return start, start + timedelta(days=6)


def month_range(day=None):
    day = day or today()
    start = day.replace(day=1)
    next_month = (start + timedelta(days=32)).replace(day=1)
    return start, next_month - timedelta(days=1)


def steps_between(user, start, end):
    if start > end:
        return 0
    total = StepLog.objects.filter(user=user, date__range=(start, end)).aggregate(t=Sum('steps'))['t']
    return total or 0


def steps_on(user, day):
    return steps_between(user, day, day)


def progress(current, target):
    percent = min(100, round(current * 100 / target)) if target else 0
    return {
        'current': current,
        'target': target,
        'percent': percent,
        'remaining': max(0, target - current),
        'done': target > 0 and current >= target,
    }


def goal_progress(goal, day=None):
    day = day or today()
    if goal.period == Goal.Period.DAILY:
        current = steps_on(goal.user, day)
    else:
        start, end = week_range(day)
        current = steps_between(goal.user, start, min(end, day))
    return progress(current, goal.target_steps)


def last_n_days(user, n=7, day=None):
    """List of (date, steps) for the last n days including today, oldest first."""
    day = day or today()
    start = day - timedelta(days=n - 1)
    by_date = dict(
        StepLog.objects.filter(user=user, date__range=(start, day)).values_list('date', 'steps')
    )
    return [(start + timedelta(days=i), by_date.get(start + timedelta(days=i), 0)) for i in range(n)]
