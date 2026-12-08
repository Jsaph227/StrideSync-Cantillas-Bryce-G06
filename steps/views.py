from datetime import timedelta

from django.contrib import messages
from django.core.paginator import Paginator
from django.db.models import Avg, Max, Sum
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from accounts.decorators import member_required

from . import services
from .forms import GoalForm, StepLogForm
from .models import Goal, StepLog

RANGES = {'7': 7, '30': 30, '90': 90}


# ---------- Step logs (members only; every lookup is scoped to request.user) ----------

@member_required
def step_list(request):
    selected = request.GET.get('range', '30')
    logs = StepLog.objects.filter(user=request.user)
    if selected in RANGES:
        logs = logs.filter(date__gte=services.today() - timedelta(days=RANGES[selected] - 1))
    else:
        selected = 'all'
    summary = logs.aggregate(total=Sum('steps'), average=Avg('steps'), best=Max('steps'))
    page = Paginator(logs, 15).get_page(request.GET.get('page'))
    return render(request, 'steps/step_list.html', {
        'page': page, 'summary': summary, 'selected': selected, 'days_logged': logs.count(),
    })


@member_required
def step_create(request):
    if request.method == 'POST':
        form = StepLogForm(request.POST, user=request.user)
        if form.is_valid():
            log = form.save()
            messages.success(request, f'Logged {log.steps:,} steps for {log.date:%b %d, %Y}.')
            return redirect(request.POST.get('next') or 'steps:list')
        messages.error(request, 'Please fix the errors below.')
    else:
        form = StepLogForm(user=request.user, initial={'date': services.today()})
    return render(request, 'steps/step_form.html', {'form': form, 'title': 'Log steps'})


@member_required
def step_update(request, pk):
    log = get_object_or_404(StepLog, pk=pk, user=request.user)
    if request.method == 'POST':
        form = StepLogForm(request.POST, instance=log, user=request.user)
        if form.is_valid():
            form.save()
            messages.success(request, 'Step entry updated.')
            return redirect('steps:list')
        messages.error(request, 'Please fix the errors below.')
    else:
        form = StepLogForm(instance=log, user=request.user)
    return render(request, 'steps/step_form.html', {'form': form, 'title': 'Edit step entry', 'log': log})


@member_required
def step_delete(request, pk):
    log = get_object_or_404(StepLog, pk=pk, user=request.user)
    if request.method == 'POST':
        log.delete()
        messages.success(request, f'Deleted the entry for {log.date:%b %d, %Y}.')
        return redirect('steps:list')
    return render(request, 'steps/step_confirm_delete.html', {'log': log})


# ---------- Goals ----------

@member_required
def goals(request):
    user_goals = {g.period: g for g in Goal.objects.filter(user=request.user)}
    cards = []
    for period, label in Goal.Period.choices:
        goal = user_goals.get(period)
        cards.append({
            'period': period,
            'label': label,
            'goal': goal,
            'progress': services.goal_progress(goal) if goal else None,
            'form': GoalForm(instance=goal, prefix=period.lower()),
        })
    return render(request, 'steps/goals.html', {'cards': cards})


@member_required
@require_POST
def goal_set(request, period):
    period = period.upper()
    if period not in Goal.Period.values:
        messages.error(request, 'Unknown goal type.')
        return redirect('steps:goals')
    goal = Goal.objects.filter(user=request.user, period=period).first() or Goal(user=request.user, period=period)
    form = GoalForm(request.POST, instance=goal, prefix=period.lower())
    if form.is_valid():
        form.save()
        messages.success(request, f'{goal.get_period_display()} goal set to {goal.target_steps:,} steps.')
    else:
        for error in form.errors.get('target_steps', []):
            messages.error(request, f'{Goal.Period(period).label} goal: {error}')
    return redirect('steps:goals')


@member_required
@require_POST
def goal_delete(request, period):
    deleted, _ = Goal.objects.filter(user=request.user, period=period.upper()).delete()
    if deleted:
        messages.success(request, 'Goal removed.')
    return redirect('steps:goals')
