from django.contrib import messages
from django.contrib.auth import get_user_model, logout, update_session_auth_hash
from django.contrib.auth.decorators import login_required
from django.contrib.auth.views import LoginView
from django.db import transaction
from django.db.models import Count, Q, Sum
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from challenges import services as challenge_services
from challenges.models import Challenge
from steps import services
from steps.models import Goal, StepLog

from .decorators import admin_required, member_required
from .forms import LoginForm, ProfileForm, RegistrationForm, StyledPasswordChangeForm

User = get_user_model()


def dashboard_url_for(user):
    return 'accounts:admin_dashboard' if user.is_admin_role else 'accounts:member_dashboard'


def home(request):
    if request.user.is_authenticated:
        return redirect(dashboard_url_for(request.user))
    return render(request, 'accounts/home.html')


# ---------- Registration / login / logout ----------

@transaction.atomic
def register(request):
    if request.user.is_authenticated:
        return redirect(dashboard_url_for(request.user))

    if request.method == 'POST':
        form = RegistrationForm(request.POST)
        if form.is_valid():
            user = form.save()
            messages.success(request, f'Account created for {user.username}. You can now log in.')
            return redirect('accounts:login')
        messages.error(request, 'Please fix the errors below.')
    else:
        form = RegistrationForm()
    return render(request, 'accounts/register.html', {'form': form})


class StrideLoginView(LoginView):
    template_name = 'accounts/login.html'
    authentication_form = LoginForm
    redirect_authenticated_user = True

    def form_valid(self, form):
        response = super().form_valid(form)
        messages.success(self.request, f'Welcome back, {form.get_user().display_name}!')
        return response

    def form_invalid(self, form):
        messages.error(self.request, 'Login failed. Check your credentials.')
        return super().form_invalid(form)


@require_POST
def logout_view(request):
    logout(request)  # Flushes the session.
    messages.info(request, 'You have been logged out.')
    return redirect('accounts:login')


# ---------- Role-based dashboards ----------

@login_required
def dashboard(request):
    """Sends each user to the dashboard for their role."""
    return redirect(dashboard_url_for(request.user))


@member_required
def member_dashboard(request):
    user = request.user
    day = services.today()
    week_start, _ = services.week_range(day)
    week = services.last_n_days(user, 7, day)
    week_max = max([s for _, s in week] + [1])
    goals = {g.period: g for g in Goal.objects.filter(user=user)}
    daily = goals.get(Goal.Period.DAILY)
    weekly = goals.get(Goal.Period.WEEKLY)

    context = {
        'today_steps': services.steps_on(user, day),
        'week_steps': services.steps_between(user, week_start, day),
        'month_steps': services.steps_between(user, *services.month_range(day)),
        'daily_goal': daily,
        'daily_progress': services.goal_progress(daily, day) if daily else None,
        'weekly_goal': weekly,
        'weekly_progress': services.goal_progress(weekly, day) if weekly else None,
        'week_bars': [
            {'date': d, 'steps': s, 'height': round(s * 100 / week_max)} for d, s in week
        ],
        'recent_logs': StepLog.objects.filter(user=user)[:5],
        'logged_today': StepLog.objects.filter(user=user, date=day).exists(),
    }

    active = list(Challenge.objects.filter(is_active=True, memberships__user=user, end_date__gte=day).distinct())
    for c in active:
        c.progress = challenge_services.challenge_progress(c, user, day)
    weekly_board = challenge_services.leaderboard(week_start, day)
    context.update({
        'active_challenges': active,
        'open_challenge_count': Challenge.objects.filter(is_active=True, end_date__gte=day)
                                                 .exclude(memberships__user=user).count(),
        'week_rank': challenge_services.rank_of(user, weekly_board),
        'week_ranked_count': len(weekly_board),
    })
    return render(request, 'accounts/member_dashboard.html', context)


@admin_required
def admin_dashboard(request):
    day = services.today()
    week_start, _ = services.week_range(day)
    challenges = (Challenge.objects.select_related('created_by')
                  .annotate(participant_count=Count('memberships')).order_by('-start_date'))
    context = {
        'total_users': User.objects.count(),
        'total_members': User.objects.filter(role=User.Role.MEMBER).count(),
        'total_admins': User.objects.filter(role=User.Role.ADMIN).count(),
        'active_members_week': StepLog.objects.filter(date__range=(week_start, day))
                                              .values('user').distinct().count(),
        'steps_week': StepLog.objects.filter(date__range=(week_start, day)).aggregate(t=Sum('steps'))['t'] or 0,
        'steps_all': StepLog.objects.aggregate(t=Sum('steps'))['t'] or 0,
        'running_challenges': [c for c in challenges if c.is_active and c.status == Challenge.Status.ONGOING],
        'challenge_count': challenges.count(),
        'top_walkers': challenge_services.leaderboard(week_start, day, limit=5),
        'recent_users': User.objects.order_by('-date_joined')[:5],
    }
    return render(request, 'accounts/admin_dashboard.html', context)


# ---------- Profile (own profile only: no user id in the URL) ----------

@login_required
def profile(request):
    return render(request, 'accounts/profile.html', {'profile_user': request.user})


@login_required
@transaction.atomic
def profile_edit(request):
    if request.method == 'POST':
        old_photo = request.user.profile_photo.name if request.user.profile_photo else None
        form = ProfileForm(request.POST, request.FILES, instance=request.user)
        if form.is_valid():
            user = form.save()
            new_photo = user.profile_photo.name if user.profile_photo else None
            if old_photo and old_photo != new_photo:
                # Remove the replaced/cleared photo only after the save is committed.
                storage = user.profile_photo.storage
                transaction.on_commit(lambda: storage.exists(old_photo) and storage.delete(old_photo))
            messages.success(request, 'Your profile has been updated.')
            return redirect('accounts:profile')
        messages.error(request, 'Please fix the errors below.')
    else:
        form = ProfileForm(instance=request.user)
    return render(request, 'accounts/profile_edit.html', {'form': form})


@login_required
def password_change(request):
    if request.method == 'POST':
        form = StyledPasswordChangeForm(request.user, request.POST)
        if form.is_valid():
            user = form.save()
            update_session_auth_hash(request, user)  # Keep the user logged in.
            messages.success(request, 'Your password has been changed.')
            return redirect('accounts:profile')
        messages.error(request, 'Please fix the errors below.')
    else:
        form = StyledPasswordChangeForm(request.user)
    return render(request, 'accounts/password_change.html', {'form': form})


# ---------- Admin: user management ----------

@admin_required
def manage_users(request):
    query = request.GET.get('q', '').strip()
    role = request.GET.get('role', '')
    users = User.objects.all().order_by('-date_joined')
    if query:
        users = users.filter(
            Q(username__icontains=query) | Q(email__icontains=query)
            | Q(first_name__icontains=query) | Q(last_name__icontains=query)
        )
    if role in User.Role.values:
        users = users.filter(role=role)
    return render(request, 'accounts/manage_users.html', {
        'users': users, 'query': query, 'role': role, 'roles': User.Role.choices,
    })


@admin_required
@require_POST
@transaction.atomic
def toggle_user_active(request, pk):
    target = get_object_or_404(User, pk=pk)
    if target == request.user:
        messages.error(request, 'You cannot deactivate your own account.')
    else:
        target.is_active = not target.is_active
        target.save(update_fields=['is_active'])
        state = 'activated' if target.is_active else 'deactivated'
        messages.success(request, f'{target.username} has been {state}.')
    return redirect('accounts:manage_users')
