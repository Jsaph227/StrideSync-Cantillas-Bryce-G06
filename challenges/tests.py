from datetime import timedelta

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from steps.models import StepLog

from . import services
from .models import Challenge, ChallengeParticipant

User = get_user_model()


def make_user(username, role=User.Role.MEMBER):
    return User.objects.create_user(username=username, email=f'{username}@example.com', password='x', role=role)


class Base(TestCase):
    def setUp(self):
        self.today = timezone.localdate()
        Challenge.objects.all().delete()  # Ignore the seeded challenges.
        self.member = make_user('member')
        self.other = make_user('other')
        self.admin = make_user('boss', User.Role.ADMIN)
        self.challenge = Challenge.objects.create(
            title='Test Week', description='d', target_steps=20000,
            start_date=self.today - timedelta(days=2), end_date=self.today + timedelta(days=4),
        )

    def log(self, user, days_ago, steps):
        return StepLog.objects.create(user=user, date=self.today - timedelta(days=days_ago), steps=steps)


class SeedTests(TestCase):
    def test_three_predefined_challenges_exist(self):
        self.assertGreaterEqual(Challenge.objects.filter(is_active=True).count(), 3)


class MemberChallengeTests(Base):
    def test_join_and_leave(self):
        self.client.force_login(self.member)
        self.client.post(reverse('challenges:join', args=[self.challenge.pk]))
        self.assertTrue(ChallengeParticipant.objects.filter(user=self.member, challenge=self.challenge).exists())
        self.client.post(reverse('challenges:join', args=[self.challenge.pk]))  # second join is harmless
        self.assertEqual(ChallengeParticipant.objects.count(), 1)
        self.client.post(reverse('challenges:leave', args=[self.challenge.pk]))
        self.assertFalse(ChallengeParticipant.objects.exists())

    def test_cannot_join_ended_or_unpublished(self):
        ended = Challenge.objects.create(title='Old', description='d', target_steps=1000,
                                         start_date=self.today - timedelta(days=10), end_date=self.today - timedelta(days=1))
        hidden = Challenge.objects.create(title='Hidden', description='d', target_steps=1000,
                                          start_date=self.today, end_date=self.today, is_active=False)
        self.client.force_login(self.member)
        self.client.post(reverse('challenges:join', args=[ended.pk]))
        self.assertEqual(self.client.post(reverse('challenges:join', args=[hidden.pk])).status_code, 404)
        self.assertEqual(self.client.get(reverse('challenges:detail', args=[hidden.pk])).status_code, 404)
        self.assertFalse(ChallengeParticipant.objects.exists())

    def test_progress_counts_only_steps_inside_window(self):
        ChallengeParticipant.objects.create(user=self.member, challenge=self.challenge)
        self.log(self.member, 0, 5000)
        self.log(self.member, 2, 7000)
        self.log(self.member, 3, 99999 - 90000)  # before the start date
        p = services.challenge_progress(self.challenge, self.member)
        self.assertEqual(p['current'], 12000)
        self.assertEqual(p['percent'], 60)
        self.assertFalse(p['done'])

    def test_challenge_leaderboard_ranks_participants_with_ties(self):
        third = make_user('third')
        for u in (self.member, self.other, third):
            ChallengeParticipant.objects.create(user=u, challenge=self.challenge)
        self.log(self.member, 0, 9000)
        self.log(self.other, 0, 9000)
        self.log(third, 0, 100)
        board = services.challenge_leaderboard(self.challenge)
        self.assertEqual([r.rank for r in board], [1, 1, 3])
        self.assertEqual(board[2].username, 'third')

    def test_list_tabs(self):
        self.client.force_login(self.member)
        self.assertContains(self.client.get(reverse('challenges:list')), 'Test Week')
        ChallengeParticipant.objects.create(user=self.member, challenge=self.challenge)
        self.assertNotContains(self.client.get(reverse('challenges:list')), 'Test Week')
        self.assertContains(self.client.get(reverse('challenges:list') + '?tab=joined'), 'Test Week')

    def test_member_cannot_manage_challenges(self):
        self.client.force_login(self.member)
        for url in (reverse('challenges:manage_list'), reverse('challenges:manage_create'),
                    reverse('challenges:manage_update', args=[self.challenge.pk]),
                    reverse('challenges:manage_delete', args=[self.challenge.pk])):
            self.assertEqual(self.client.get(url).status_code, 403, url)
        self.assertEqual(self.client.post(reverse('challenges:manage_delete', args=[self.challenge.pk])).status_code, 403)
        self.assertTrue(Challenge.objects.filter(pk=self.challenge.pk).exists())

    def test_dashboard_shows_joined_challenge(self):
        ChallengeParticipant.objects.create(user=self.member, challenge=self.challenge)
        self.client.force_login(self.member)
        response = self.client.get(reverse('accounts:member_dashboard'))
        self.assertEqual(response.context['active_challenges'], [self.challenge])


class AdminChallengeTests(Base):
    def setUp(self):
        super().setUp()
        self.client.force_login(self.admin)

    def data(self, **overrides):
        data = {'title': 'New One', 'description': 'Walk!', 'target_steps': 50000,
                'start_date': self.today, 'end_date': self.today + timedelta(days=6), 'is_active': 'on'}
        data.update(overrides)
        return data

    def test_create_update_delete(self):
        self.client.post(reverse('challenges:manage_create'), self.data())
        challenge = Challenge.objects.get(title='New One')
        self.assertEqual(challenge.created_by, self.admin)
        self.client.post(reverse('challenges:manage_update', args=[challenge.pk]), self.data(target_steps=60000))
        challenge.refresh_from_db()
        self.assertEqual(challenge.target_steps, 60000)
        self.client.post(reverse('challenges:manage_delete', args=[challenge.pk]))
        self.assertFalse(Challenge.objects.filter(pk=challenge.pk).exists())

    def test_validation(self):
        response = self.client.post(reverse('challenges:manage_create'),
                                    self.data(end_date=self.today - timedelta(days=1)))
        self.assertIn('end_date', response.context['form'].errors)
        response = self.client.post(reverse('challenges:manage_create'), self.data(title='test week'))
        self.assertIn('title', response.context['form'].errors)
        response = self.client.post(reverse('challenges:manage_create'), self.data(target_steps=10))
        self.assertIn('target_steps', response.context['form'].errors)

    def test_admin_cannot_join(self):
        self.assertEqual(self.client.post(reverse('challenges:join', args=[self.challenge.pk])).status_code, 403)

    def test_admin_dashboard_loads(self):
        self.log(self.member, 0, 1234)
        response = self.client.get(reverse('accounts:admin_dashboard'))
        self.assertEqual(response.context['steps_week'], 1234)
        self.assertEqual(response.context['top_walkers'][0].username, 'member')


class LeaderboardTests(Base):
    def test_overall_leaderboard_excludes_admins_inactive_and_other_periods(self):
        self.log(self.member, 0, 5000)
        self.log(self.other, 0, 8000)
        self.log(self.admin, 0, 99999)
        inactive = make_user('gone')
        inactive.is_active = False
        inactive.save()
        self.log(inactive, 0, 99999)
        self.log(self.member, 400, 50000)  # far in the past

        self.client.force_login(self.member)
        rows = self.client.get(reverse('challenges:leaderboard') + '?period=week').context['rows']
        self.assertEqual([r.username for r in rows], ['other', 'member'])
        rows = self.client.get(reverse('challenges:leaderboard') + '?period=all').context['rows']
        self.assertEqual(rows[0].username, 'member')
        self.assertEqual(rows[0].total, 55000)

    def test_leaderboard_requires_login(self):
        self.assertEqual(self.client.get(reverse('challenges:leaderboard')).status_code, 302)
