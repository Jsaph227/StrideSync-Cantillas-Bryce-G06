from django.contrib.auth import get_user_model
import io
import shutil
import tempfile

from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from PIL import Image
from django.urls import reverse

User = get_user_model()
PASSWORD = 'Str0ng-pass-123'


def make_user(username='member', role=User.Role.MEMBER, **extra):
    return User.objects.create_user(
        username=username, email=f'{username}@example.com', password=PASSWORD, role=role, **extra
    )


class RegistrationTests(TestCase):
    url = reverse('accounts:register')

    def data(self, **overrides):
        data = {
            'first_name': 'Juan', 'last_name': 'Dela Cruz', 'username': 'juan',
            'email': 'Juan@Example.com', 'password1': PASSWORD, 'password2': PASSWORD,
        }
        data.update(overrides)
        return data

    def test_register_creates_member_with_hashed_password(self):
        response = self.client.post(self.url, self.data(), follow=True)
        self.assertRedirects(response, reverse('accounts:login'))
        self.assertContains(response, 'Account created')
        user = User.objects.get(username='juan')
        self.assertEqual(user.role, User.Role.MEMBER)
        self.assertEqual(user.email, 'juan@example.com')
        self.assertNotEqual(user.password, PASSWORD)
        self.assertTrue(user.password.startswith(('pbkdf2_', 'argon2', 'bcrypt', 'scrypt')))

    def test_required_fields(self):
        response = self.client.post(self.url, {})
        form = response.context['form']
        for field in ('first_name', 'last_name', 'username', 'email', 'password1', 'password2'):
            self.assertIn(field, form.errors)

    def test_invalid_email(self):
        response = self.client.post(self.url, self.data(email='not-an-email'))
        self.assertIn('email', response.context['form'].errors)

    def test_duplicate_username_and_email(self):
        make_user('juan')
        response = self.client.post(self.url, self.data(username='JUAN', email='juan@example.com'))
        errors = response.context['form'].errors
        self.assertIn('username', errors)
        self.assertIn('email', errors)

    def test_password_confirmation_must_match(self):
        response = self.client.post(self.url, self.data(password2='different-Pass-9'))
        self.assertIn('password2', response.context['form'].errors)
        self.assertFalse(User.objects.filter(username='juan').exists())

    def test_cannot_register_as_admin(self):
        self.client.post(self.url, self.data(role='ADMIN'))
        self.assertEqual(User.objects.get(username='juan').role, User.Role.MEMBER)


class LoginLogoutTests(TestCase):
    def setUp(self):
        self.member = make_user('member')
        self.admin = make_user('boss', role=User.Role.ADMIN)

    def test_member_login_goes_to_member_dashboard(self):
        response = self.client.post(reverse('accounts:login'), {'username': 'member', 'password': PASSWORD}, follow=True)
        self.assertRedirects(response, reverse('accounts:member_dashboard'))

    def test_admin_login_goes_to_admin_dashboard(self):
        response = self.client.post(reverse('accounts:login'), {'username': 'boss', 'password': PASSWORD}, follow=True)
        self.assertRedirects(response, reverse('accounts:admin_dashboard'))

    def test_login_with_email(self):
        response = self.client.post(reverse('accounts:login'), {'username': 'member@example.com', 'password': PASSWORD})
        self.assertEqual(response.status_code, 302)

    def test_invalid_credentials_show_error(self):
        response = self.client.post(reverse('accounts:login'), {'username': 'member', 'password': 'wrong'})
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'Invalid username/email or password')

    def test_inactive_user_cannot_log_in(self):
        self.member.is_active = False
        self.member.save()
        response = self.client.post(reverse('accounts:login'), {'username': 'member', 'password': PASSWORD})
        self.assertEqual(response.status_code, 200)
        self.assertNotIn('_auth_user_id', self.client.session)

    def test_logout_ends_session(self):
        self.client.force_login(self.member)
        response = self.client.post(reverse('accounts:logout'))
        self.assertRedirects(response, reverse('accounts:login'))
        self.assertNotIn('_auth_user_id', self.client.session)
        response = self.client.get(reverse('accounts:member_dashboard'))
        self.assertEqual(response.status_code, 302)

    def test_logout_requires_post(self):
        self.client.force_login(self.member)
        self.assertEqual(self.client.get(reverse('accounts:logout')).status_code, 405)


class AccessControlTests(TestCase):
    def setUp(self):
        self.member = make_user('member')
        self.admin = make_user('boss', role=User.Role.ADMIN)

    def test_logged_out_users_are_sent_to_login(self):
        for name in ('dashboard', 'member_dashboard', 'admin_dashboard', 'profile', 'profile_edit', 'manage_users'):
            url = reverse(f'accounts:{name}')
            response = self.client.get(url)
            self.assertRedirects(response, f"{reverse('accounts:login')}?next={url}", msg_prefix=name)

    def test_member_cannot_open_admin_pages(self):
        self.client.force_login(self.member)
        self.assertEqual(self.client.get(reverse('accounts:admin_dashboard')).status_code, 403)
        self.assertEqual(self.client.get(reverse('accounts:manage_users')).status_code, 403)

    def test_admin_cannot_open_member_dashboard(self):
        self.client.force_login(self.admin)
        self.assertEqual(self.client.get(reverse('accounts:member_dashboard')).status_code, 403)

    def test_superuser_is_admin(self):
        su = User.objects.create_superuser('root', 'root@example.com', PASSWORD)
        self.assertEqual(su.role, User.Role.ADMIN)

    def test_admin_can_deactivate_member_but_not_self(self):
        self.client.force_login(self.admin)
        self.client.post(reverse('accounts:toggle_user_active', args=[self.member.pk]))
        self.member.refresh_from_db()
        self.assertFalse(self.member.is_active)
        self.client.post(reverse('accounts:toggle_user_active', args=[self.admin.pk]))
        self.admin.refresh_from_db()
        self.assertTrue(self.admin.is_active)


class ProfileTests(TestCase):
    def setUp(self):
        self.member = make_user('member', first_name='Ana', last_name='Cruz')
        self.other = make_user('other')
        self.client.force_login(self.member)

    def test_view_own_profile(self):
        response = self.client.get(reverse('accounts:profile'))
        self.assertContains(response, 'member@example.com')
        self.assertNotContains(response, 'other@example.com')

    def test_update_profile(self):
        response = self.client.post(reverse('accounts:profile_edit'), {
            'first_name': 'Ana', 'last_name': 'Santos', 'email': 'ana@example.com',
            'contact_number': '09171234567', 'bio': 'Walker',
        }, follow=True)
        self.assertContains(response, 'profile has been updated')
        self.member.refresh_from_db()
        self.assertEqual(self.member.last_name, 'Santos')
        self.assertEqual(self.member.contact_number, '09171234567')

    def test_email_must_stay_unique(self):
        response = self.client.post(reverse('accounts:profile_edit'), {
            'first_name': 'Ana', 'last_name': 'Cruz', 'email': 'other@example.com',
        })
        self.assertIn('email', response.context['form'].errors)

    def test_invalid_contact_number(self):
        response = self.client.post(reverse('accounts:profile_edit'), {
            'first_name': 'Ana', 'last_name': 'Cruz', 'email': 'member@example.com', 'contact_number': 'abc',
        })
        self.assertIn('contact_number', response.context['form'].errors)

    def test_change_password_keeps_user_logged_in(self):
        new = 'An0ther-pass-456'
        self.client.post(reverse('accounts:password_change'), {
            'old_password': PASSWORD, 'new_password1': new, 'new_password2': new,
        })
        self.member.refresh_from_db()
        self.assertTrue(self.member.check_password(new))
        self.assertEqual(self.client.get(reverse('accounts:profile')).status_code, 200)

    def test_upload_profile_photo(self):
        media = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, media, ignore_errors=True)
        buffer = io.BytesIO()
        Image.new('RGB', (10, 10), 'green').save(buffer, 'PNG')
        photo = SimpleUploadedFile('me.png', buffer.getvalue(), content_type='image/png')
        with override_settings(MEDIA_ROOT=media):
            self.client.post(reverse('accounts:profile_edit'), {
                'first_name': 'Ana', 'last_name': 'Cruz', 'email': 'member@example.com', 'profile_photo': photo,
            })
        self.member.refresh_from_db()
        self.assertTrue(self.member.profile_photo.name.startswith('profile_photos/'))

    def test_non_image_upload_rejected(self):
        bad = SimpleUploadedFile('me.png', b'not an image', content_type='image/png')
        response = self.client.post(reverse('accounts:profile_edit'), {
            'first_name': 'Ana', 'last_name': 'Cruz', 'email': 'member@example.com', 'profile_photo': bad,
        })
        self.assertIn('profile_photo', response.context['form'].errors)
