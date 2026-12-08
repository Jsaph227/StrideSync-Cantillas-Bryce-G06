from datetime import date, timedelta

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from . import services
from .models import Goal, StepLog

User = get_user_model()


def make_user(username, role=User.Role.MEMBER):
    return User.objects.create_user(username=username, email=f'{username}@example.com', password='x', role=role)


class StepLogTests(TestCase):
    def setUp(self):
        self.member = make_user('member')
        self.other = make_user('other')
        self.client.force_login(self.member)
        self.today = timezone.localdate()

    def test_log_steps(self):
        response = self.client.post(reverse('steps:create'), {'date': self.today, 'steps': 8500}, follow=True)
        self.assertContains(response, 'Logged 8,500 steps')
        self.assertEqual(StepLog.objects.get(user=self.member).steps, 8500)

    def test_rejects_future_dates_zero_and_huge_values(self):
        url = reverse('steps:create')
        self.assertIn('date', self.client.post(url, {'date': self.today + timedelta(days=1), 'steps': 10}).context['form'].errors)
        self.assertIn('steps', self.client.post(url, {'date': self.today, 'steps': 0}).context['form'].errors)
        self.assertIn('steps', self.client.post(url, {'date': self.today, 'steps': 100001}).context['form'].errors)
        self.assertIn('steps', self.client.post(url, {'date': self.today, 'steps': 'abc'}).context['form'].errors)
        self.assertFalse(StepLog.objects.exists())

    def test_one_entry_per_day(self):
        StepLog.objects.create(user=self.member, date=self.today, steps=100)
        response = self.client.post(reverse('steps:create'), {'date': self.today, 'steps': 200})
        self.assertIn('date', response.context['form'].errors)
        # Another user can still log the same date.
        StepLog.objects.create(user=self.other, date=self.today, steps=100)

    def test_edit_and_delete_own_entry(self):
        log = StepLog.objects.create(user=self.member, date=self.today, steps=100)
        self.client.post(reverse('steps:update', args=[log.pk]), {'date': self.today, 'steps': 4321})
        log.refresh_from_db()
        self.assertEqual(log.steps, 4321)
        self.client.post(reverse('steps:delete', args=[log.pk]))
        self.assertFalse(StepLog.objects.filter(pk=log.pk).exists())

    def test_cannot_touch_other_users_entries(self):
        log = StepLog.objects.create(user=self.other, date=self.today, steps=100)
        self.assertEqual(self.client.get(reverse('steps:update', args=[log.pk])).status_code, 404)
        self.assertEqual(self.client.post(reverse('steps:delete', args=[log.pk])).status_code, 404)
        self.assertNotContains(self.client.get(reverse('steps:list')), '100</strong>')

    def test_history_only_shows_own_entries(self):
        StepLog.objects.create(user=self.member, date=self.today, steps=1111)
        StepLog.objects.create(user=self.other, date=self.today, steps=2222)
        response = self.client.get(reverse('steps:list') + '?range=all')
        self.assertContains(response, '1,111')
        self.assertNotContains(response, '2,222')

    def test_admin_and_anonymous_cannot_use_step_pages(self):
        self.client.force_login(make_user('boss', User.Role.ADMIN))
        self.assertEqual(self.client.get(reverse('steps:list')).status_code, 403)
        self.client.logout()
        self.assertEqual(self.client.get(reverse('steps:list')).status_code, 302)


class GoalTests(TestCase):
    def setUp(self):
        self.member = make_user('member')
        self.client.force_login(self.member)

    def test_set_update_and_remove_goal(self):
        self.client.post(reverse('steps:goal_set', args=['daily']), {'daily-target_steps': 8000})
        self.assertEqual(Goal.objects.get(user=self.member, period='DAILY').target_steps, 8000)
        self.client.post(reverse('steps:goal_set', args=['daily']), {'daily-target_steps': 10000})
        self.assertEqual(Goal.objects.filter(user=self.member).count(), 1)
        self.assertEqual(Goal.objects.get(user=self.member).target_steps, 10000)
        self.client.post(reverse('steps:goal_delete', args=['daily']))
        self.assertFalse(Goal.objects.exists())

    def test_invalid_goal(self):
        response = self.client.post(reverse('steps:goal_set', args=['weekly']), {'weekly-target_steps': 5}, follow=True)
        self.assertFalse(Goal.objects.exists())
        self.assertContains(response, 'Weekly goal')

    def test_unknown_period(self):
        self.client.post(reverse('steps:goal_set', args=['yearly']), {'yearly-target_steps': 5000})
        self.assertFalse(Goal.objects.exists())


class ServiceTests(TestCase):
    def setUp(self):
        self.member = make_user('member')

    def test_week_range_is_monday_to_sunday(self):
        start, end = services.week_range(date(2026, 12, 10))  # Thursday
        self.assertEqual(start, date(2026, 12, 7))
        self.assertEqual(end, date(2026, 12, 13))

    def test_month_range(self):
        self.assertEqual(services.month_range(date(2026, 2, 14)), (date(2026, 2, 1), date(2026, 2, 28)))
        self.assertEqual(services.month_range(date(2026, 12, 31)), (date(2026, 12, 1), date(2026, 12, 31)))

    def test_goal_progress(self):
        day = date(2026, 12, 10)
        StepLog.objects.create(user=self.member, date=day, steps=6000)
        StepLog.objects.create(user=self.member, date=day - timedelta(days=1), steps=9000)
        StepLog.objects.create(user=self.member, date=day - timedelta(days=7), steps=9999)  # last week
        daily = Goal.objects.create(user=self.member, period='DAILY', target_steps=8000)
        weekly = Goal.objects.create(user=self.member, period='WEEKLY', target_steps=15000)
        self.assertEqual(services.goal_progress(daily, day)['percent'], 75)
        weekly_progress = services.goal_progress(weekly, day)
        self.assertEqual(weekly_progress['current'], 15000)
        self.assertTrue(weekly_progress['done'])

    def test_dashboard_shows_totals(self):
        StepLog.objects.create(user=self.member, date=timezone.localdate(), steps=4321)
        self.client.force_login(self.member)
        response = self.client.get(reverse('accounts:member_dashboard'))
        self.assertEqual(response.context['today_steps'], 4321)


class HistoryFilterExportTests(TestCase):
    """ISS-01: custom date-range filter and CSV export for step history."""

    def setUp(self):
        self.member = make_user('member')
        self.other = make_user('other')
        self.today = timezone.localdate()
        for days_ago, steps in ((0, 1000), (5, 2000), (40, 3000)):
            StepLog.objects.create(user=self.member, date=self.today - timedelta(days=days_ago), steps=steps)
        StepLog.objects.create(user=self.other, date=self.today, steps=7777)
        self.client.force_login(self.member)

    def test_custom_range_filters_history(self):
        start = (self.today - timedelta(days=10)).isoformat()
        response = self.client.get(reverse('steps:list'), {'start': start, 'end': self.today.isoformat()})
        self.assertEqual(response.context['selected'], 'custom')
        self.assertEqual(response.context['summary']['total'], 3000)

    def test_invalid_custom_range_shows_error(self):
        response = self.client.get(reverse('steps:list'), {
            'start': self.today.isoformat(), 'end': (self.today - timedelta(days=3)).isoformat(),
        })
        self.assertContains(response, 'must be on or after')
        self.assertEqual(response.context['days_logged'], 0)

    def test_future_start_rejected(self):
        response = self.client.get(reverse('steps:list'), {'start': (self.today + timedelta(days=2)).isoformat()})
        self.assertContains(response, 'cannot be in the future')

    def test_csv_export_contains_only_own_rows(self):
        response = self.client.get(reverse('steps:export'), {'range': 'all'})
        self.assertEqual(response['Content-Type'], 'text/csv; charset=utf-8')
        body = response.content.decode()
        self.assertIn('Date,Steps,Notes', body)
        self.assertIn('3000', body)
        self.assertNotIn('7777', body)

    def test_csv_export_neutralises_formulas(self):
        StepLog.objects.filter(user=self.member).update(notes='=HYPERLINK("x")')
        body = self.client.get(reverse('steps:export'), {'range': 'all'}).content.decode()
        self.assertIn("'=HYPERLINK", body)

    def test_export_requires_member_login(self):
        self.client.logout()
        self.assertEqual(self.client.get(reverse('steps:export')).status_code, 302)
