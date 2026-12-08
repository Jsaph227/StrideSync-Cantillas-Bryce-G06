"""Hardening tests: error pages, CSRF, POST-only deletes, DB constraints, transactions, query counts."""

import io
import shutil
import tempfile
from datetime import timedelta
from unittest import mock

from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.db import IntegrityError, transaction
from django.test import Client, RequestFactory, TestCase, override_settings
from django.urls import reverse
from django.utils import timezone
from PIL import Image

from challenges.models import Challenge
from steps.models import Goal, StepLog
from stridesync.views import server_error

User = get_user_model()


def make_user(username, role=User.Role.MEMBER):
    return User.objects.create_user(username=username, email=f'{username}@example.com', password='x', role=role)


@override_settings(DEBUG=False)
class ErrorPageTests(TestCase):
    def setUp(self):
        self.member = make_user('member')

    def test_custom_404_for_unknown_url(self):
        response = self.client.get('/this-page-does-not-exist/')
        self.assertEqual(response.status_code, 404)
        self.assertContains(response, '404 · Page not found', status_code=404)

    def test_custom_404_for_unknown_record_id(self):
        self.client.force_login(self.member)
        response = self.client.get(reverse('steps:update', args=[999999]))
        self.assertContains(response, '404 · Page not found', status_code=404)

    def test_custom_500_page_without_traceback(self):
        self.client.force_login(self.member)
        self.client.raise_request_exception = False
        with mock.patch('steps.services.steps_on', side_effect=RuntimeError('boom')):
            response = self.client.get(reverse('accounts:member_dashboard'))
        self.assertEqual(response.status_code, 500)
        self.assertContains(response, 'Something went wrong', status_code=500)
        self.assertNotContains(response, 'Traceback', status_code=500)
        self.assertNotContains(response, 'boom', status_code=500)

    def test_500_handler_renders_without_context(self):
        response = server_error(RequestFactory().get('/'))
        self.assertEqual(response.status_code, 500)
        self.assertIn(b'Something went wrong', response.content)


class CsrfAndMethodTests(TestCase):
    def setUp(self):
        self.member = make_user('member')
        self.log = StepLog.objects.create(user=self.member, date=timezone.localdate(), steps=500)

    def test_post_without_csrf_token_is_rejected(self):
        client = Client(enforce_csrf_checks=True)
        client.force_login(self.member)
        response = client.post(reverse('steps:delete', args=[self.log.pk]))
        self.assertContains(response, 'Your form expired', status_code=403)
        self.assertTrue(StepLog.objects.filter(pk=self.log.pk).exists())

    def test_delete_via_get_only_shows_confirmation(self):
        self.client.force_login(self.member)
        response = self.client.get(reverse('steps:delete', args=[self.log.pk]))
        self.assertContains(response, 'Delete this entry?')
        self.assertTrue(StepLog.objects.filter(pk=self.log.pk).exists())

    def test_post_only_actions_reject_get(self):
        Goal.objects.create(user=self.member, period='DAILY', target_steps=5000)
        self.client.force_login(self.member)
        self.assertEqual(self.client.get(reverse('steps:goal_delete', args=['daily'])).status_code, 405)
        self.assertEqual(self.client.get(reverse('steps:goal_set', args=['daily'])).status_code, 405)
        self.assertTrue(Goal.objects.exists())

    def test_redirect_after_post_prevents_resubmission(self):
        self.client.force_login(self.member)
        response = self.client.post(reverse('steps:create'), {
            'date': timezone.localdate() - timedelta(days=1), 'steps': 4000,
        })
        self.assertEqual(response.status_code, 302)


class DatabaseConstraintTests(TestCase):
    """Bad data is rejected by PostgreSQL itself, even if a form is bypassed."""

    def setUp(self):
        self.member = make_user('member')

    def assert_rejected(self, create):
        with self.assertRaises(IntegrityError), transaction.atomic():
            create()

    def test_steps_out_of_range(self):
        self.assert_rejected(lambda: StepLog.objects.create(user=self.member, steps=0))
        self.assert_rejected(lambda: StepLog.objects.create(user=self.member, steps=100_001))

    def test_duplicate_day(self):
        StepLog.objects.create(user=self.member, steps=10)
        self.assert_rejected(lambda: StepLog.objects.create(user=self.member, steps=20))

    def test_goal_limits_and_period(self):
        self.assert_rejected(lambda: Goal.objects.create(user=self.member, period='DAILY', target_steps=5))
        self.assert_rejected(lambda: Goal.objects.create(user=self.member, period='YEARLY', target_steps=5000))

    def test_challenge_dates_and_target(self):
        today = timezone.localdate()
        self.assert_rejected(lambda: Challenge.objects.create(
            title='Bad', description='x', target_steps=5000, start_date=today, end_date=today - timedelta(days=1)))
        self.assert_rejected(lambda: Challenge.objects.create(
            title='Tiny', description='x', target_steps=10, start_date=today, end_date=today))

    def test_invalid_role(self):
        self.assert_rejected(lambda: User.objects.filter(pk=self.member.pk).update(role='HACKER'))

    def test_deleting_user_cascades_to_their_logs(self):
        StepLog.objects.create(user=self.member, steps=10)
        self.member.delete()
        self.assertFalse(StepLog.objects.exists())

    def test_deleting_admin_keeps_their_challenges(self):
        admin = make_user('boss', User.Role.ADMIN)
        today = timezone.localdate()
        challenge = Challenge.objects.create(title='Keep', description='x', target_steps=5000,
                                             start_date=today, end_date=today, created_by=admin)
        admin.delete()
        challenge.refresh_from_db()
        self.assertIsNone(challenge.created_by)


class TransactionAndQueryTests(TestCase):
    def test_replaced_profile_photo_is_deleted_after_commit(self):
        member = make_user('member')
        self.client.force_login(member)
        media = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, media, ignore_errors=True)

        def png():
            buffer = io.BytesIO()
            Image.new('RGB', (5, 5), 'red').save(buffer, 'PNG')
            return SimpleUploadedFile('p.png', buffer.getvalue(), content_type='image/png')

        data = {'first_name': 'A', 'last_name': 'B', 'email': 'member@example.com'}
        with override_settings(MEDIA_ROOT=media):
            self.client.post(reverse('accounts:profile_edit'), {**data, 'profile_photo': png()})
            member.refresh_from_db()
            first = member.profile_photo.name
            storage = member.profile_photo.storage
            with self.captureOnCommitCallbacks(execute=True):
                self.client.post(reverse('accounts:profile_edit'), {**data, 'profile_photo': png()})
            member.refresh_from_db()
            self.assertNotEqual(member.profile_photo.name, first)
            self.assertFalse(storage.exists(first))
            self.assertTrue(storage.exists(member.profile_photo.name))

    def test_challenge_management_list_query_count_does_not_grow(self):
        admin = make_user('boss', User.Role.ADMIN)
        self.client.force_login(admin)
        today = timezone.localdate()

        def add(n):
            for i in range(n):
                Challenge.objects.create(title=f'C{Challenge.objects.count()}-{i}', description='x',
                                         target_steps=5000, start_date=today, end_date=today, created_by=admin)

        add(1)
        before = self._count(reverse('challenges:manage_list'))
        add(5)
        self.assertEqual(self._count(reverse('challenges:manage_list')), before)

    def _count(self, url):
        from django.db import connection
        from django.test.utils import CaptureQueriesContext
        with CaptureQueriesContext(connection) as ctx:
            self.client.get(url)
        return len(ctx.captured_queries)
