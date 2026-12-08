from datetime import date

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db import transaction
from django.db.models import Count
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from accounts.decorators import admin_required, member_required
from steps import services as step_services

from . import services
from .forms import ChallengeForm
from .models import Challenge, ChallengeParticipant


# ---------- Members ----------

@member_required
def challenge_list(request):
    tab = request.GET.get('tab', 'available')
    joined_ids = set(
        ChallengeParticipant.objects.filter(user=request.user).values_list('challenge_id', flat=True)
    )
    published = (Challenge.objects.filter(is_active=True).select_related('created_by')
                 .annotate(participant_count=Count('memberships')))

    if tab == 'joined':
        challenges = [c for c in published if c.pk in joined_ids and c.status != Challenge.Status.ENDED]
    elif tab == 'past':
        challenges = [c for c in published if c.status == Challenge.Status.ENDED]
    else:
        tab = 'available'
        challenges = [c for c in published if c.pk not in joined_ids and c.is_joinable]

    for c in challenges:
        c.joined = c.pk in joined_ids
        if c.joined:
            c.progress = services.challenge_progress(c, request.user)
    return render(request, 'challenges/challenge_list.html', {'challenges': challenges, 'tab': tab})


@login_required
def challenge_detail(request, pk):
    queryset = Challenge.objects.all() if request.user.is_admin_role else Challenge.objects.filter(is_active=True)
    challenge = get_object_or_404(queryset, pk=pk)
    board = services.challenge_leaderboard(challenge)
    joined = request.user.is_member_role and challenge.memberships.filter(user=request.user).exists()
    return render(request, 'challenges/challenge_detail.html', {
        'challenge': challenge,
        'board': board,
        'joined': joined,
        'my_progress': services.challenge_progress(challenge, request.user) if joined else None,
        'my_rank': services.rank_of(request.user, board) if joined else None,
    })


@member_required
@require_POST
@transaction.atomic
def challenge_join(request, pk):
    challenge = get_object_or_404(Challenge, pk=pk, is_active=True)
    if not challenge.is_joinable:
        messages.error(request, 'This challenge has already ended.')
    else:
        _, created = ChallengeParticipant.objects.get_or_create(challenge=challenge, user=request.user)
        if created:
            messages.success(request, f'You joined "{challenge.title}". Good luck!')
        else:
            messages.info(request, 'You are already in this challenge.')
    return redirect('challenges:detail', pk=pk)


@member_required
@require_POST
@transaction.atomic
def challenge_leave(request, pk):
    challenge = get_object_or_404(Challenge, pk=pk)
    deleted, _ = ChallengeParticipant.objects.filter(challenge=challenge, user=request.user).delete()
    if deleted:
        messages.success(request, f'You left "{challenge.title}".')
    return redirect('challenges:list')


# ---------- Leaderboard (both roles) ----------

PERIODS = {'week': 'This week', 'month': 'This month', 'all': 'All time'}


@login_required
def leaderboard(request):
    period = request.GET.get('period', 'week')
    if period not in PERIODS:
        period = 'week'
    today = step_services.today()
    if period == 'week':
        start, _ = step_services.week_range(today)
    elif period == 'month':
        start, _ = step_services.month_range(today)
    else:
        start = date(2000, 1, 1)
    rows = services.leaderboard(start, today, limit=50)
    return render(request, 'challenges/leaderboard.html', {
        'rows': rows, 'period': period, 'periods': PERIODS,
        'my_rank': services.rank_of(request.user, rows),
    })


# ---------- Admin: manage challenges ----------

@admin_required
def manage_list(request):
    challenges = (Challenge.objects.select_related('created_by')
                  .annotate(participant_count=Count('memberships')).order_by('-start_date'))
    return render(request, 'challenges/manage_list.html', {'challenges': challenges})


@admin_required
@transaction.atomic
def manage_create(request):
    form = ChallengeForm(request.POST or None, initial={'start_date': step_services.today()})
    if request.method == 'POST':
        if form.is_valid():
            challenge = form.save(commit=False)
            challenge.created_by = request.user
            challenge.save()
            messages.success(request, f'Challenge "{challenge.title}" created.')
            return redirect('challenges:manage_list')
        messages.error(request, 'Please fix the errors below.')
    return render(request, 'challenges/manage_form.html', {'form': form, 'title': 'New challenge'})


@admin_required
@transaction.atomic
def manage_update(request, pk):
    challenge = get_object_or_404(Challenge, pk=pk)
    form = ChallengeForm(request.POST or None, instance=challenge)
    if request.method == 'POST':
        if form.is_valid():
            form.save()
            messages.success(request, f'Challenge "{challenge.title}" updated.')
            return redirect('challenges:manage_list')
        messages.error(request, 'Please fix the errors below.')
    return render(request, 'challenges/manage_form.html', {'form': form, 'title': 'Edit challenge', 'challenge': challenge})


@admin_required
@transaction.atomic
def manage_delete(request, pk):
    challenge = get_object_or_404(Challenge, pk=pk)
    if request.method == 'POST':
        title = challenge.title
        challenge.delete()
        messages.success(request, f'Challenge "{title}" deleted.')
        return redirect('challenges:manage_list')
    return render(request, 'challenges/manage_confirm_delete.html', {
        'challenge': challenge, 'participant_count': challenge.memberships.count(),
    })
