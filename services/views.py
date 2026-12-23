from decimal import Decimal

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.core.paginator import Paginator
from django.db.models import Q
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_POST

from accounts.utils import add_error_messages, get_student_profile, is_admin_user, serve_protected_file
from .forms import (
    EventCertificateForm,
    FeedbackForm,
    FeeRecordForm,
    LeaveApplicationForm,
    PaymentRecordForm,
    SupportRequestForm,
)
from .models import (
    Announcement,
    BookIssue,
    CollegeEvent,
    EventRegistration,
    Feedback,
    FeeRecord,
    LeaveApplication,
    LibraryBook,
    Notification,
    PaymentRecord,
    SupportRequest,
)


def _paginate(request, qs, per_page=10):
    return Paginator(qs, per_page).get_page(request.GET.get('page'))


# ---------------------------------------------------------------------------
# FEE MANAGEMENT
# ---------------------------------------------------------------------------
@login_required
def fee_list(request):
    all_fees = FeeRecord.objects.filter(student=request.user).prefetch_related('payments')
    q = request.GET.get('q', '').strip()
    status_filter = request.GET.get('status', '').strip()
    category_filter = request.GET.get('category', '').strip()

    fees = all_fees
    if status_filter:
        fees = fees.filter(status=status_filter)
    if category_filter:
        fees = fees.filter(category=category_filter)
    if q:
        fees = fees.filter(Q(title__icontains=q) | Q(category__icontains=q) | Q(notes__icontains=q))

    payments = PaymentRecord.objects.filter(student=request.user).select_related('fee_record')
    pay_q = request.GET.get('pay_q', '').strip()
    if pay_q:
        payments = payments.filter(
            Q(receipt_number__icontains=pay_q)
            | Q(transaction_reference__icontains=pay_q)
            | Q(fee_record__title__icontains=pay_q)
        )

    total_fees = sum((f.total_amount for f in all_fees), Decimal('0.00'))
    total_paid = sum((f.paid_amount for f in all_fees), Decimal('0.00'))
    total_pending = max(Decimal('0.00'), total_fees - total_paid)

    return render(request, 'services/fee_list.html', {
        'fees': fees,
        'payments': payments,
        'total_fees': total_fees,
        'total_paid': total_paid,
        'total_pending': total_pending,
        'status_filter': status_filter,
        'category_filter': category_filter,
        'q': q,
        'pay_q': pay_q,
        'categories': FeeRecord.CATEGORY_CHOICES,
        'statuses': FeeRecord.STATUS_CHOICES,
    })


@login_required
def fee_create(request):
    if request.method == 'POST':
        form = FeeRecordForm(request.POST)
        if form.is_valid():
            fee = form.save(commit=False)
            fee.student = request.user
            fee.save()
            messages.success(request, f'Fee record "{fee.title}" saved.')
            return redirect('services:fee_list')
        add_error_messages(request, form)
    else:
        profile = get_student_profile(request.user)
        form = FeeRecordForm(initial={'semester': profile.semester if profile else ''})
    return render(request, 'services/fee_form.html', {'form': form, 'title': 'Add Fee Record'})


@login_required
def fee_edit(request, pk):
    fee = get_object_or_404(FeeRecord, pk=pk, student=request.user)
    if request.method == 'POST':
        form = FeeRecordForm(request.POST, instance=fee)
        if form.is_valid():
            form.save()
            messages.success(request, 'Fee record updated.')
            return redirect('services:fee_list')
        add_error_messages(request, form)
    else:
        form = FeeRecordForm(instance=fee)
    return render(request, 'services/fee_form.html', {'form': form, 'title': 'Edit Fee Record', 'fee': fee})


@login_required
@require_POST
def fee_delete(request, pk):
    fee = get_object_or_404(FeeRecord, pk=pk, student=request.user)
    fee.delete()
    messages.success(request, 'Fee record deleted.')
    return redirect('services:fee_list')


@login_required
def payment_create(request, fee_pk):
    fee = get_object_or_404(FeeRecord, pk=fee_pk, student=request.user)
    if fee.pending_amount <= 0:
        messages.info(request, 'This fee record is already fully paid.')
        return redirect('services:fee_list')
    if request.method == 'POST':
        form = PaymentRecordForm(request.POST, fee_record=fee)
        if form.is_valid():
            pay = form.save(commit=False)
            pay.fee_record = fee
            pay.student = request.user
            pay.save()
            messages.success(request, f'Payment recorded. Receipt #{pay.receipt_number}.')
            return redirect('services:receipt_view', pk=pay.pk)
        add_error_messages(request, form)
    else:
        form = PaymentRecordForm(fee_record=fee, initial={'amount_paid': fee.pending_amount})
    return render(request, 'services/payment_form.html', {'form': form, 'fee': fee})


@login_required
def receipt_view(request, pk):
    payment = get_object_or_404(PaymentRecord.objects.select_related('fee_record'), pk=pk)
    if payment.student_id != request.user.id and not is_admin_user(request.user):
        raise PermissionDenied('You cannot view another student\'s receipt.')
    profile = get_student_profile(payment.student)
    return render(request, 'services/receipt.html', {'payment': payment, 'profile': profile})


# ---------------------------------------------------------------------------
# LIBRARY MANAGEMENT
# ---------------------------------------------------------------------------
@login_required
def library_list(request):
    books = LibraryBook.objects.all()
    q = request.GET.get('q', '').strip()
    category = request.GET.get('category', '').strip()
    avail = request.GET.get('availability', '').strip()

    if q:
        books = books.filter(Q(title__icontains=q) | Q(author__icontains=q) | Q(isbn__icontains=q))
    if category:
        books = books.filter(category=category)
    if avail == 'available':
        books = books.filter(available_copies__gt=0)
    elif avail == 'unavailable':
        books = books.filter(available_copies=0)

    categories = sorted(set(c for c in LibraryBook.objects.values_list('category', flat=True) if c))
    my_issues = BookIssue.objects.filter(student=request.user).select_related('book')
    active_issues = [i for i in my_issues if not i.return_date]
    overdue_issues = [i for i in active_issues if i.is_overdue]
    total_fines = sum((i.fine_amount for i in my_issues if not i.fine_paid), Decimal('0.00'))

    page_obj = _paginate(request, books, 12)
    return render(request, 'services/library_list.html', {
        'page_obj': page_obj,
        'categories': categories,
        'q': q,
        'category': category,
        'avail': avail,
        'my_issues': my_issues,
        'active_count': len(active_issues),
        'overdue_count': len(overdue_issues),
        'total_fines': total_fines,
    })


# ---------------------------------------------------------------------------
# LEAVE MANAGEMENT
# ---------------------------------------------------------------------------
@login_required
def leave_list(request):
    qs = LeaveApplication.objects.filter(student=request.user)
    status_filter = request.GET.get('status', '').strip()
    if status_filter:
        qs = qs.filter(status=status_filter)
    counts = {
        'Pending': LeaveApplication.objects.filter(student=request.user, status='Pending').count(),
        'Approved': LeaveApplication.objects.filter(student=request.user, status='Approved').count(),
        'Rejected': LeaveApplication.objects.filter(student=request.user, status='Rejected').count(),
        'Cancelled': LeaveApplication.objects.filter(student=request.user, status='Cancelled').count(),
    }
    page_obj = _paginate(request, qs, 10)
    return render(request, 'services/leave_list.html', {
        'page_obj': page_obj,
        'counts': counts,
        'status_filter': status_filter,
    })


@login_required
def leave_create(request):
    if request.method == 'POST':
        form = LeaveApplicationForm(request.POST, request.FILES)
        if form.is_valid():
            leave = form.save(commit=False)
            leave.student = request.user
            leave.status = 'Pending'
            leave.save()
            messages.success(request, 'Leave application submitted.')
            return redirect('services:leave_list')
        add_error_messages(request, form)
    else:
        form = LeaveApplicationForm()
    return render(request, 'services/leave_form.html', {'form': form, 'title': 'Apply for Leave'})


@login_required
@require_POST
def leave_cancel(request, pk):
    leave = get_object_or_404(LeaveApplication, pk=pk, student=request.user)
    if leave.status != 'Pending':
        messages.warning(request, 'Only pending leave applications can be cancelled.')
    else:
        leave.status = 'Cancelled'
        leave.save(update_fields=['status', 'updated_at'])
        messages.info(request, 'Leave application cancelled.')
    return redirect('services:leave_list')


@login_required
def leave_document_download(request, pk):
    leave = get_object_or_404(LeaveApplication, pk=pk)
    if leave.student_id != request.user.id and not is_admin_user(request.user):
        raise PermissionDenied('Not authorized to access this document.')
    return serve_protected_file(leave.supporting_document)


# ---------------------------------------------------------------------------
# EVENTS & ACTIVITIES
# ---------------------------------------------------------------------------
@login_required
def event_list(request):
    tab = request.GET.get('tab', 'all')
    category = request.GET.get('category', '').strip()
    q = request.GET.get('q', '').strip()

    events = CollegeEvent.objects.filter(is_active=True)
    if category:
        events = events.filter(category=category)
    if q:
        events = events.filter(Q(title__icontains=q) | Q(description__icontains=q) | Q(venue__icontains=q))

    my_regs = {r.event_id: r for r in EventRegistration.objects.filter(student=request.user).select_related('event')}
    registered_list = [r for r in my_regs.values() if r.status != 'Cancelled']

    event_cards = [{'event': ev, 'registration': my_regs.get(ev.id)} for ev in events]
    return render(request, 'services/event_list.html', {
        'event_cards': event_cards,
        'registered_list': registered_list,
        'categories': CollegeEvent.CATEGORY_CHOICES,
        'category': category,
        'q': q,
        'tab': tab,
    })


@login_required
def event_detail(request, pk):
    event = get_object_or_404(CollegeEvent, pk=pk)
    registration = EventRegistration.objects.filter(event=event, student=request.user).first()
    return render(request, 'services/event_detail.html', {'event': event, 'registration': registration})


@login_required
@require_POST
def event_register(request, pk):
    event = get_object_or_404(CollegeEvent, pk=pk, is_active=True)
    if event.registration_deadline and event.registration_deadline < timezone.localdate():
        messages.error(request, 'Registration deadline for this event has passed.')
        return redirect('services:event_detail', pk=pk)
    existing = EventRegistration.objects.filter(event=event, student=request.user).first()
    if existing and existing.status != 'Cancelled':
        messages.info(request, 'You are already registered for this event.')
        return redirect('services:event_detail', pk=pk)
    if event.is_full:
        messages.error(request, 'This event has reached maximum capacity.')
        return redirect('services:event_detail', pk=pk)
    if existing:
        existing.status = 'Registered'
        existing.save(update_fields=['status', 'updated_at'])
    else:
        EventRegistration.objects.create(event=event, student=request.user, status='Registered')
    messages.success(request, f'Successfully registered for "{event.title}"!')
    return redirect('services:event_detail', pk=pk)


@login_required
@require_POST
def event_cancel_registration(request, pk):
    reg = get_object_or_404(EventRegistration, event_id=pk, student=request.user)
    reg.status = 'Cancelled'
    reg.save(update_fields=['status', 'updated_at'])
    messages.info(request, f'Registration for "{reg.event.title}" cancelled.')
    return redirect('services:event_list')


@login_required
def event_upload_certificate(request, pk):
    reg = get_object_or_404(EventRegistration.objects.select_related('event'), pk=pk, student=request.user)
    if request.method == 'POST':
        form = EventCertificateForm(request.POST, request.FILES, instance=reg)
        if form.is_valid():
            form.save()
            messages.success(request, 'Certificate uploaded successfully.')
            return redirect('services:event_detail', pk=reg.event_id)
        add_error_messages(request, form)
    else:
        form = EventCertificateForm(instance=reg)
    return render(request, 'services/certificate_form.html', {'form': form, 'registration': reg})


@login_required
def certificate_download(request, pk):
    reg = get_object_or_404(EventRegistration, pk=pk)
    if reg.student_id != request.user.id and not is_admin_user(request.user):
        raise PermissionDenied('Not authorized to download this certificate.')
    return serve_protected_file(reg.certificate)


# ---------------------------------------------------------------------------
# NOTIFICATIONS
# ---------------------------------------------------------------------------
@login_required
def notification_list(request):
    qs = Notification.objects.filter(recipient=request.user)
    category = request.GET.get('category', '').strip()
    read_filter = request.GET.get('status', '').strip()
    if category:
        qs = qs.filter(category=category)
    if read_filter == 'unread':
        qs = qs.filter(is_read=False)
    elif read_filter == 'read':
        qs = qs.filter(is_read=True)

    unread_count = Notification.objects.filter(recipient=request.user, is_read=False).count()
    page_obj = _paginate(request, qs, 15)
    return render(request, 'services/notification_list.html', {
        'page_obj': page_obj,
        'unread_count': unread_count,
        'category': category,
        'status_filter': read_filter,
        'categories': Notification.CATEGORY_CHOICES,
    })


@login_required
@require_POST
def notification_mark_read(request, pk):
    notif = get_object_or_404(Notification, pk=pk, recipient=request.user)
    notif.is_read = True
    notif.save(update_fields=['is_read'])
    if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
        unread = Notification.objects.filter(recipient=request.user, is_read=False).count()
        return JsonResponse({'ok': True, 'unread_count': unread})
    return redirect('services:notification_list')


@login_required
@require_POST
def notification_mark_all_read(request):
    Notification.objects.filter(recipient=request.user, is_read=False).update(is_read=True)
    if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
        return JsonResponse({'ok': True, 'unread_count': 0})
    messages.success(request, 'All notifications marked as read.')
    return redirect('services:notification_list')


@login_required
@require_POST
def notification_delete(request, pk):
    notif = get_object_or_404(Notification, pk=pk, recipient=request.user)
    notif.delete()
    messages.success(request, 'Notification deleted.')
    return redirect('services:notification_list')


# ---------------------------------------------------------------------------
# ANNOUNCEMENTS
# ---------------------------------------------------------------------------
@login_required
def announcement_list(request):
    profile = get_student_profile(request.user)
    qs = Announcement.objects.all()
    if profile and not is_admin_user(request.user):
        if profile.department_id:
            qs = qs.filter(Q(department__isnull=True) | Q(department_id=profile.department_id))
        else:
            qs = qs.filter(department__isnull=True)
        if profile.semester:
            qs = qs.filter(Q(semester='') | Q(semester=profile.semester))

    q = request.GET.get('q', '').strip()
    category = request.GET.get('category', '').strip()
    if q:
        qs = qs.filter(Q(title__icontains=q) | Q(content__icontains=q))
    if category:
        qs = qs.filter(category=category)

    page_obj = _paginate(request, qs, 10)
    return render(request, 'services/announcement_list.html', {
        'page_obj': page_obj,
        'q': q,
        'category': category,
        'categories': Announcement.CATEGORY_CHOICES,
    })


# ---------------------------------------------------------------------------
# FEEDBACK & SUPPORT
# ---------------------------------------------------------------------------
@login_required
def feedback_list(request):
    feedbacks = Feedback.objects.filter(student=request.user)
    supports = SupportRequest.objects.filter(student=request.user).select_related('department')
    tab = request.GET.get('tab', 'feedback')
    return render(request, 'services/feedback_list.html', {
        'feedbacks': feedbacks,
        'supports': supports,
        'tab': tab,
    })


@login_required
def feedback_create(request):
    if request.method == 'POST':
        form = FeedbackForm(request.POST)
        if form.is_valid():
            fb = form.save(commit=False)
            fb.student = request.user
            fb.save()
            messages.success(request, 'Your feedback has been submitted.')
            return redirect('services:feedback_list')
        add_error_messages(request, form)
    else:
        form = FeedbackForm()
    return render(request, 'services/feedback_form.html', {'form': form, 'title': 'Submit Feedback / Complaint'})


@login_required
def support_create(request):
    if request.method == 'POST':
        form = SupportRequestForm(request.POST)
        if form.is_valid():
            sr = form.save(commit=False)
            sr.student = request.user
            sr.save()
            messages.success(request, 'Your support request has been submitted.')
            return redirect('/services/feedback/?tab=support')
        add_error_messages(request, form)
    else:
        form = SupportRequestForm()
    return render(request, 'services/support_form.html', {'form': form, 'title': 'Submit Support Request'})
