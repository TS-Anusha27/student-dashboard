import csv
from collections import defaultdict
from decimal import Decimal

from django.conf import settings
from django.contrib import messages
from django.contrib.auth import get_user_model
from django.contrib.auth.decorators import login_required
from django.core.paginator import Paginator
from django.db.models import Q
from django.http import Http404, HttpResponse, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_POST

from academics.models import (
    AcademicGradingConfiguration,
    Assignment,
    AssignmentSubmission,
    Attendance,
    Course,
    Examination,
    Result,
    StudyMaterial,
    Subject,
    Timetable,
)
from academics.views import _compute_attendance_summary, _visible_group_filter, _visible_materials_filter
from accounts.models import Department, Faculty, StudentProfile
from accounts.utils import add_error_messages, admin_required, get_student_profile, is_admin_user, notify_user
from services.models import (
    Announcement,
    BookIssue,
    CollegeEvent,
    EventRegistration,
    Feedback,
    FeeRecord,
    LeaveApplication,
    LibraryBook,
    Notification,
    SupportRequest,
)
from .admin_registry import ADMIN_MODULES

User = get_user_model()


# ---------------------------------------------------------------------------
# STUDENT DASHBOARD HOME
# ---------------------------------------------------------------------------
@login_required
def student_home(request):
    user = request.user
    profile = get_student_profile(user)
    today = timezone.localdate()
    today_name = today.strftime('%A')

    # Attendance KPI
    attendance_qs = Attendance.objects.filter(student=user)
    att_overall, subject_rows = _compute_attendance_summary(attendance_qs)
    attendance_pct = att_overall['percentage']
    low_subjects = [s for s in subject_rows if s['is_low']]

    # Courses / Subjects KPI
    total_courses = Course.objects.filter(_visible_group_filter(user)).count()

    # Assignments KPI
    assignments_qs = Assignment.objects.filter(_visible_group_filter(user)).prefetch_related('submissions')
    pending_assignments_count = 0
    completed_assignments_count = 0
    upcoming_assignments = []
    for a in assignments_qs:
        sub = next((s for s in a.submissions.all() if s.student_id == user.id), None)
        if sub:
            completed_assignments_count += 1
        else:
            pending_assignments_count += 1
            upcoming_assignments.append({'assignment': a, 'is_overdue': a.due_date < today})
    upcoming_assignments = upcoming_assignments[:5]

    # Examinations KPI
    upcoming_exams_qs = Examination.objects.filter(_visible_group_filter(user), exam_date__gte=today).order_by('exam_date', 'start_time')
    upcoming_exams_count = upcoming_exams_qs.count()
    upcoming_exams = list(upcoming_exams_qs[:5])

    # Results / CGPA KPI
    results_qs = Result.objects.filter(student=user)
    cgpa = Result.calculate_gpa(results_qs)

    # Today's timetable
    today_timetable = Timetable.objects.filter(_visible_group_filter(user), day=today_name).order_by('start_time')

    # Recent notifications & announcements
    recent_notifications = Notification.objects.filter(recipient=user)[:5]
    ann_qs = Announcement.objects.all()
    if profile and not is_admin_user(user):
        if profile.department_id:
            ann_qs = ann_qs.filter(Q(department__isnull=True) | Q(department_id=profile.department_id))
        else:
            ann_qs = ann_qs.filter(department__isnull=True)
        if profile.semester:
            ann_qs = ann_qs.filter(Q(semester='') | Q(semester=profile.semester))
    recent_announcements = ann_qs[:4]

    # Recent activities (built purely from actual DB timestamps)
    activities = []
    for rec in attendance_qs[:3]:
        activities.append({'icon': 'check-square', 'text': f'Attendance marked ({rec.status}) for {rec.subject_name}', 'time': rec.created_at, 'color': 'blue'})
    for sub in AssignmentSubmission.objects.filter(student=user).select_related('assignment')[:3]:
        activities.append({'icon': 'upload', 'text': f'Submitted assignment "{sub.assignment.title}"', 'time': sub.submitted_at, 'color': 'mint'})
    for lv in LeaveApplication.objects.filter(student=user)[:2]:
        activities.append({'icon': 'calendar-off', 'text': f'Leave application ({lv.leave_type}) — {lv.status}', 'time': lv.created_at, 'color': 'peach'})
    for ev in EventRegistration.objects.filter(student=user).select_related('event')[:2]:
        activities.append({'icon': 'sparkles', 'text': f'Event registration: {ev.event.title}', 'time': ev.registered_at, 'color': 'pink'})
    activities.sort(key=lambda x: x['time'], reverse=True)
    activities = activities[:6]

    return render(request, 'dashboard/student_home.html', {
        'profile': profile,
        'today': today,
        'today_name': today_name,
        'attendance_pct': attendance_pct,
        'att_overall': att_overall,
        'subject_rows': subject_rows[:6],
        'low_subjects': low_subjects,
        'threshold': settings.LOW_ATTENDANCE_THRESHOLD,
        'total_courses': total_courses,
        'pending_assignments_count': pending_assignments_count,
        'completed_assignments_count': completed_assignments_count,
        'upcoming_assignments': upcoming_assignments,
        'upcoming_exams_count': upcoming_exams_count,
        'upcoming_exams': upcoming_exams,
        'cgpa': cgpa,
        'results_count': results_qs.count(),
        'today_timetable': today_timetable,
        'recent_notifications': recent_notifications,
        'recent_announcements': recent_announcements,
        'activities': activities,
        'has_grading_config': AcademicGradingConfiguration.objects.exists(),
    })


@login_required
def dashboard_charts_api(request):
    """Return dynamic Chart.js datasets derived strictly from the logged-in student's DB records."""
    user = request.user
    att_qs = Attendance.objects.filter(student=user)
    _, subject_rows = _compute_attendance_summary(att_qs)

    results_qs = Result.objects.filter(student=user)
    by_sem = defaultdict(list)
    for r in results_qs:
        by_sem[r.semester].append(r)
    sem_labels = sorted(by_sem.keys(), key=lambda s: (int(s) if s.isdigit() else 99, s))
    sem_percentages = [
        round(sum((float(x.percentage) for x in by_sem[s]), 0.0) / len(by_sem[s]), 1)
        for s in sem_labels
    ]
    sem_sgpas = [float(Result.calculate_gpa(by_sem[s])) if Result.calculate_gpa(by_sem[s]) is not None else None for s in sem_labels]

    subj_marks = list(results_qs.order_by('semester', 'subject_name')[:10])

    return JsonResponse({
        'attendance': {
            'labels': [s['subject'] for s in subject_rows],
            'values': [s['percentage'] for s in subject_rows],
            'present': sum(s['present'] for s in subject_rows),
            'absent': sum(s['absent'] for s in subject_rows),
        },
        'performance': {
            'semester_labels': [f'Sem {s}' for s in sem_labels],
            'semester_avg_pct': sem_percentages,
            'semester_sgpa': sem_sgpas,
            'subject_labels': [r.subject_name for r in subj_marks],
            'subject_pct': [float(r.percentage) for r in subj_marks],
        },
    })


# ---------------------------------------------------------------------------
# GLOBAL SEARCH
# ---------------------------------------------------------------------------
@login_required
def global_search(request):
    q = request.GET.get('q', '').strip()
    user = request.user
    results = {}
    if q:
        results = {
            'courses': Course.objects.filter(_visible_group_filter(user)).filter(Q(course_name__icontains=q) | Q(course_code__icontains=q))[:10],
            'assignments': Assignment.objects.filter(_visible_group_filter(user)).filter(Q(title__icontains=q) | Q(subject_name__icontains=q))[:10],
            'materials': StudyMaterial.objects.filter(_visible_materials_filter(user)).filter(Q(title__icontains=q) | Q(subject_name__icontains=q))[:10],
            'exams': Examination.objects.filter(_visible_group_filter(user)).filter(Q(exam_name__icontains=q) | Q(subject_name__icontains=q))[:10],
            'events': CollegeEvent.objects.filter(is_active=True).filter(Q(title__icontains=q) | Q(description__icontains=q))[:10],
            'announcements': Announcement.objects.filter(Q(title__icontains=q) | Q(content__icontains=q))[:10],
            'books': LibraryBook.objects.filter(Q(title__icontains=q) | Q(author__icontains=q) | Q(isbn__icontains=q))[:10],
        }
        total = sum(len(v) for v in results.values())
    else:
        total = 0
    return render(request, 'dashboard/search_results.html', {'q': q, 'results': results, 'total': total})


# ---------------------------------------------------------------------------
# ADMINISTRATOR DASHBOARD
# ---------------------------------------------------------------------------
@admin_required
def admin_home(request):
    stats = {
        'students': StudentProfile.objects.count(),
        'faculty': Faculty.objects.count(),
        'departments': Department.objects.count(),
        'courses': Course.objects.count(),
        'subjects': Subject.objects.count(),
        'assignments': Assignment.objects.count(),
        'pending_leaves': LeaveApplication.objects.filter(status='Pending').count(),
        'open_feedback': Feedback.objects.filter(status='Open').count(),
        'open_support': SupportRequest.objects.filter(status__in=('Open', 'In Progress')).count(),
        'books': LibraryBook.objects.count(),
        'events': CollegeEvent.objects.count(),
        'announcements': Announcement.objects.count(),
        'exams': Examination.objects.count(),
        'results': Result.objects.count(),
        'fees': FeeRecord.objects.count(),
        'grading_bands': AcademicGradingConfiguration.objects.count(),
    }
    recent_students = StudentProfile.objects.select_related('user', 'department').order_by('-created_at')[:6]
    pending_leaves = LeaveApplication.objects.select_related('student').filter(status='Pending')[:6]
    unevaluated_subs = AssignmentSubmission.objects.select_related('assignment', 'student').filter(is_evaluated=False)[:6]
    modules_list = [
        {'slug': slug, **cfg}
        for slug, cfg in ADMIN_MODULES.items()
    ]
    return render(request, 'dashboard/admin_home.html', {
        'stats': stats,
        'recent_students': recent_students,
        'pending_leaves': pending_leaves,
        'unevaluated_subs': unevaluated_subs,
        'modules_list': modules_list,
    })


def _get_module_or_404(slug):
    cfg = ADMIN_MODULES.get(slug)
    if not cfg:
        raise Http404('Admin module not found.')
    return cfg


def _attr_display(obj, col):
    val = getattr(obj, col, None)
    if callable(val):
        return val()
    if val is None or val == '':
        return '—'
    if isinstance(val, bool):
        return 'Yes' if val else 'No'
    return val


@admin_required
def admin_module_list(request, module):
    cfg = _get_module_or_404(module)
    model = cfg['model']
    qs = model.objects.all()
    q = request.GET.get('q', '').strip()
    if q and cfg.get('search_fields'):
        query = Q()
        for f in cfg['search_fields']:
            query |= Q(**{f'{f}__icontains': q})
        qs = qs.filter(query)

    # CSV export
    if request.GET.get('export') == 'csv':
        response = HttpResponse(content_type='text/csv')
        response['Content-Disposition'] = f'attachment; filename="{module}_export.csv"'
        writer = csv.writer(response)
        writer.writerow(cfg['headers'])
        for obj in qs:
            writer.writerow([_attr_display(obj, col) for col in cfg['columns']])
        return response

    paginator = Paginator(qs, 15)
    page_obj = paginator.get_page(request.GET.get('page'))
    rows = [
        {
            'pk': obj.pk,
            'obj': obj,
            'cells': [_attr_display(obj, col) for col in cfg['columns']],
        }
        for obj in page_obj
    ]
    return render(request, 'dashboard/admin_module_list.html', {
        'module_slug': module,
        'cfg': cfg,
        'page_obj': page_obj,
        'rows': rows,
        'q': q,
        'total_count': qs.count(),
        'modules_list': [{'slug': s, 'title': c['title'], 'icon': c['icon']} for s, c in ADMIN_MODULES.items()],
    })


@admin_required
def admin_module_create(request, module):
    cfg = _get_module_or_404(module)
    if not cfg.get('can_create', True):
        messages.info(request, f'New {cfg["singular"]} records are created by students or via dedicated actions.')
        return redirect('dashboard:admin_module_list', module=module)
    form_cls = cfg['form']
    if request.method == 'POST':
        form = form_cls(request.POST, request.FILES)
        if form.is_valid():
            obj = form.save(commit=False)
            if module == 'materials' and not getattr(obj, 'uploaded_by_id', None):
                obj.uploaded_by = request.user
            if module == 'announcements' and not getattr(obj, 'posted_by_id', None):
                obj.posted_by = request.user
            if module == 'events' and not getattr(obj, 'created_by_id', None):
                obj.created_by = request.user
            if module == 'library' and not getattr(obj, 'added_by_id', None):
                obj.added_by = request.user
            obj.save()
            messages.success(request, f'{cfg["singular"]} created successfully.')
            return redirect('dashboard:admin_module_list', module=module)
        add_error_messages(request, form)
    else:
        form = form_cls()
    return render(request, 'dashboard/admin_module_form.html', {
        'module_slug': module,
        'cfg': cfg,
        'form': form,
        'is_edit': False,
        'modules_list': [{'slug': s, 'title': c['title'], 'icon': c['icon']} for s, c in ADMIN_MODULES.items()],
    })


@admin_required
def admin_module_edit(request, module, pk):
    cfg = _get_module_or_404(module)
    obj = get_object_or_404(cfg['model'], pk=pk)
    form_cls = cfg['form']
    if request.method == 'POST':
        form = form_cls(request.POST, request.FILES, instance=obj)
        if form.is_valid():
            saved = form.save(commit=False)
            notify_kind = cfg.get('notify_on_save')
            if notify_kind == 'leave':
                saved.reviewed_by = request.user
                saved.reviewed_at = timezone.now()
                saved.save()
                notify_user(
                    saved.student,
                    f'Leave Application {saved.status}',
                    f'Your {saved.leave_type} ({saved.start_date} to {saved.end_date}) has been marked {saved.status}. {saved.admin_remarks}'.strip(),
                    category='leave',
                    link='/services/leave/',
                )
            elif notify_kind == 'submission':
                saved.evaluated_by = request.user
                saved.evaluated_at = timezone.now()
                saved.save()
                notify_user(
                    saved.student,
                    f'Assignment Evaluated: {saved.assignment.title}',
                    f'Marks: {saved.marks_obtained} / {saved.assignment.max_marks}. {saved.feedback}'.strip(),
                    category='assignment',
                    link=f'/academics/assignments/{saved.assignment_id}/',
                )
            elif notify_kind in ('feedback', 'support'):
                saved.responded_by = request.user
                saved.responded_at = timezone.now()
                saved.save()
                notify_user(
                    saved.student,
                    f'Response to your {notify_kind}: {saved.subject}',
                    f'Status: {saved.status}. {saved.response}'.strip(),
                    category='support',
                    link='/services/feedback/',
                )
            else:
                saved.save()
            messages.success(request, f'{cfg["singular"]} updated successfully.')
            return redirect('dashboard:admin_module_list', module=module)
        add_error_messages(request, form)
    else:
        form = form_cls(instance=obj)
    return render(request, 'dashboard/admin_module_form.html', {
        'module_slug': module,
        'cfg': cfg,
        'form': form,
        'obj': obj,
        'is_edit': True,
        'modules_list': [{'slug': s, 'title': c['title'], 'icon': c['icon']} for s, c in ADMIN_MODULES.items()],
    })


@admin_required
@require_POST
def admin_module_delete(request, module, pk):
    cfg = _get_module_or_404(module)
    obj = get_object_or_404(cfg['model'], pk=pk)
    obj.delete()
    messages.success(request, f'{cfg["singular"]} deleted.')
    return redirect('dashboard:admin_module_list', module=module)


@admin_required
def admin_student_detail(request, pk):
    profile = get_object_or_404(StudentProfile.objects.select_related('user', 'department'), pk=pk)
    u = profile.user
    att_overall, subject_rows = _compute_attendance_summary(Attendance.objects.filter(student=u))
    results = Result.objects.filter(student=u)
    cgpa = Result.calculate_gpa(results)
    fees = FeeRecord.objects.filter(student=u)
    leaves = LeaveApplication.objects.filter(student=u)[:5]
    return render(request, 'dashboard/admin_student_detail.html', {
        'profile': profile,
        'att_overall': att_overall,
        'subject_rows': subject_rows,
        'results': results,
        'cgpa': cgpa,
        'fees': fees,
        'leaves': leaves,
        'modules_list': [{'slug': s, 'title': c['title'], 'icon': c['icon']} for s, c in ADMIN_MODULES.items()],
    })


@admin_required
@require_POST
def admin_toggle_student_active(request, pk):
    profile = get_object_or_404(StudentProfile.objects.select_related('user'), pk=pk)
    u = profile.user
    u.is_active = not u.is_active
    u.save(update_fields=['is_active'])
    profile.academic_status = 'Active' if u.is_active else 'Inactive'
    profile.save(update_fields=['academic_status', 'updated_at'])
    state = 'activated' if u.is_active else 'deactivated'
    messages.success(request, f'Student account "{profile.full_name}" has been {state}.')
    return redirect('dashboard:admin_student_detail', pk=pk)


@admin_required
@require_POST
def admin_recalculate_results(request):
    if not AcademicGradingConfiguration.objects.exists():
        messages.warning(request, 'Add at least one grading band before recalculating results.')
        return redirect('dashboard:admin_module_list', module='grading')
    count = 0
    for r in Result.objects.all():
        r.save()
        count += 1
    messages.success(request, f'Recalculated grades and grade points for {count} result record(s).')
    return redirect('dashboard:admin_module_list', module='results')


# ---------------------------------------------------------------------------
# ERROR HANDLERS
# ---------------------------------------------------------------------------
def error_403(request, exception=None):
    return render(request, 'errors/403.html', status=403)


def error_404(request, exception=None):
    return render(request, 'errors/404.html', status=404)


def error_500(request):
    return render(request, 'errors/500.html', status=500)
