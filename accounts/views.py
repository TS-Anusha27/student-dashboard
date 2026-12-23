from django.contrib import messages
from django.contrib.auth import login, logout, update_session_auth_hash
from django.contrib.auth.decorators import login_required
from django.contrib.auth.views import (
    PasswordResetCompleteView,
    PasswordResetConfirmView,
    PasswordResetDoneView,
    PasswordResetView,
)
from django.shortcuts import redirect, render
from django.urls import reverse_lazy
from django.views.decorators.http import require_POST

from .forms import (
    StudentLoginForm,
    StudentProfileEditForm,
    StudentRegistrationForm,
    StudentSettingsForm,
    StyledPasswordChangeForm,
)
from .models import Department, StudentProfile
from .utils import add_error_messages, is_admin_user


def register_view(request):
    if request.user.is_authenticated:
        return redirect('dashboard:home')
    if request.method == 'POST':
        form = StudentRegistrationForm(request.POST)
        if form.is_valid():
            form.save()
            messages.success(
                request,
                'Registration successful! Please sign in with your Register Number or Email.',
            )
            return redirect('accounts:login')
        add_error_messages(request, form)
    else:
        form = StudentRegistrationForm()
    departments = Department.objects.all().order_by('name')
    return render(request, 'accounts/register.html', {'form': form, 'departments': departments})


def login_view(request):
    if request.user.is_authenticated:
        return redirect('dashboard:admin_home' if is_admin_user(request.user) else 'dashboard:home')
    if request.method == 'POST':
        form = StudentLoginForm(request.POST)
        if form.is_valid():
            user = form.user_cache
            login(request, user)
            if form.cleaned_data.get('remember_me'):
                request.session.set_expiry(60 * 60 * 24 * 30)  # 30 days
            else:
                request.session.set_expiry(0)  # expire on browser close
            messages.success(request, f'Welcome back, {user.get_full_name() or user.username}!')
            next_url = request.GET.get('next')
            if next_url and next_url.startswith('/'):
                return redirect(next_url)
            if is_admin_user(user) and not hasattr(user, 'student_profile'):
                return redirect('dashboard:admin_home')
            return redirect('dashboard:home')
        add_error_messages(request, form)
    else:
        form = StudentLoginForm()
    return render(request, 'accounts/login.html', {'form': form})


@require_POST
def logout_view(request):
    logout(request)
    messages.info(request, 'You have been signed out safely.')
    return redirect('accounts:login')


@login_required
def profile_view(request):
    profile = getattr(request.user, 'student_profile', None)
    return render(request, 'accounts/profile.html', {'profile': profile})


@login_required
def profile_edit_view(request):
    profile = getattr(request.user, 'student_profile', None)
    if profile is None:
        messages.warning(request, 'Administrator accounts do not have a student profile record.')
        return redirect('accounts:profile')
    if request.method == 'POST':
        form = StudentProfileEditForm(request.POST, request.FILES, instance=profile)
        if form.is_valid():
            form.save()
            messages.success(request, 'Your profile has been updated.')
            return redirect('accounts:profile')
        add_error_messages(request, form)
    else:
        form = StudentProfileEditForm(instance=profile)
    departments = Department.objects.all().order_by('name')
    return render(request, 'accounts/profile_edit.html', {'form': form, 'profile': profile, 'departments': departments})


@login_required
def change_password_view(request):
    if request.method == 'POST':
        form = StyledPasswordChangeForm(request.user, request.POST)
        if form.is_valid():
            user = form.save()
            update_session_auth_hash(request, user)
            messages.success(request, 'Your password has been updated successfully.')
            return redirect('accounts:settings')
        add_error_messages(request, form)
    else:
        form = StyledPasswordChangeForm(request.user)
    return render(request, 'accounts/change_password.html', {'form': form})


@login_required
def settings_view(request):
    profile = getattr(request.user, 'student_profile', None)
    if request.method == 'POST':
        if profile is None:
            new_email = (request.POST.get('email') or '').strip().lower()
            if new_email:
                request.user.email = new_email
                request.user.save(update_fields=['email'])
                messages.success(request, 'Account email updated.')
            return redirect('accounts:settings')
        form = StudentSettingsForm(request.POST, instance=profile)
        if form.is_valid():
            form.save()
            messages.success(request, 'Settings saved successfully.')
            return redirect('accounts:settings')
        add_error_messages(request, form)
    else:
        form = StudentSettingsForm(instance=profile) if profile else None
    return render(request, 'accounts/settings.html', {'form': form, 'profile': profile})


class CustomPasswordResetView(PasswordResetView):
    template_name = 'accounts/password_reset.html'
    email_template_name = 'accounts/password_reset_email.txt'
    subject_template_name = 'accounts/password_reset_subject.txt'
    success_url = reverse_lazy('accounts:password_reset_done')


class CustomPasswordResetDoneView(PasswordResetDoneView):
    template_name = 'accounts/password_reset_done.html'


class CustomPasswordResetConfirmView(PasswordResetConfirmView):
    template_name = 'accounts/password_reset_confirm.html'
    success_url = reverse_lazy('accounts:password_reset_complete')


class CustomPasswordResetCompleteView(PasswordResetCompleteView):
    template_name = 'accounts/password_reset_complete.html'
