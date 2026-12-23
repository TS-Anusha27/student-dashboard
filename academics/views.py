import calendar
import csv
from collections import defaultdict
from datetime import date, timedelta
from decimal import Decimal

from django.conf import settings
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.core.paginator import Paginator
from django.db.models import Q
from django.http import HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_POST

from accounts.models import Department, Faculty
from accounts.utils import (
    add_error_messages,
    get_student_profile,
    is_admin_user,
    notify_user,
    serve_protected_file,
)
from .forms import (
    AssignmentForm,
    AssignmentSubmissionForm,
    AttendanceForm,
    CourseForm,
    ExaminationForm,
    ResultForm,
    StudyMaterialForm,
    TimetableForm,
)
from .models import (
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


def _visible_group_filter(user, field_prefix=''):
    """Return Q matching records owned by user OR shared by admin for user's dept/semester."""
    profile = get_student_profile(user)
    shared_q = Q(**{f'{field_prefix}owner__isnull': True})
    if profile:
        if profile.department_id:
            shared_q &= (Q(**{f'{field_prefix}department__isnull': True}) | Q(**{f'{field_prefix}department_id': profile.department_id}))
        else:
            shared_q &= Q(**{f'{field_prefix}department__isnull': True})
        if profile.semester:
            shared_q &= (Q(**{f'{field_prefix}semester': ''}) | Q(**{f'{field_prefix}semester': profile.semester}))
    return Q(**{f'{field_prefix}owner': user}) | shared_q


def _subject_suggestions(user):
    names = set()
    names.update(Subject.objects.filter(Q(owner=user) | Q(owner__isnull=True)).values_list('subject_name', flat=True))
    names.update(Course.objects.filter(Q(owner=user) | Q(owner__isnull=True)).values_list('course_name', flat=True))
    names.update(Attendance.objects.filter(student=user).values_list('subject_name', flat=True))
    return sorted(n for n in names if n)


def _faculty_suggestions():
    return list(Faculty.objects.values_list('full_name', flat=True).order_by('full_name'))


def _dept_suggestions():
    return list(Department.objects.values_list('name', flat=True).order_by('name'))


def _paginate(request, qs, per_page=10):
    paginator = Paginator(qs, per_page)
    return paginator.get_page(request.GET.get('page'))


# ---------------------------------------------------------------------------
# COURSES
# ---------------------------------------------------------------------------
@login_required
def course_list(request):
    qs = Course.objects.filter(_visible_group_filter(request.user)).select_related('department', 'faculty')
    q = request.GET.get('q', '').strip()
    semester = request.GET.get('semester', '').strip()
    if q:
        qs = qs.filter(
            Q(course_name__icontains=q)
            | Q(course_code__icontains=q)
            | Q(faculty_name__icontains=q)
            | Q(department_name__icontains=q)
        )
    if semester:
        qs = qs.filter(semester=semester)
    semesters = sorted(set(Course.objects.filter(_visible_group_filter(request.user)).values_list('semester', flat=True)))
    page_obj = _paginate(request, qs, 12)
    return render(request, 'academics/course_list.html', {
        'page_obj': page_obj,
        'q': q,
        'semester': semester,
        'semesters': semesters,
        'total_count': qs.count(),
    })


@login_required
def course_create(request):
    if request.method == 'POST':
        form = CourseForm(request.POST)
        if form.is_valid():
            course = form.save(commit=False)
            course.owner = request.user
            if course.department_name:
                dept = Department.objects.filter(name__iexact=course.department_name.strip()).first()
                if dept:
                    course.department = dept
            course.save()
            messages.success(request, f'Course "{course.course_name}" added successfully.')
            return redirect('academics:course_list')
        add_error_messages(request, form)
    else:
        profile = get_student_profile(request.user)
        initial = {}
        if profile:
            initial['department_name'] = profile.display_department if profile.display_department != 'Not specified' else ''
            initial['semester'] = profile.semester
        form = CourseForm(initial=initial)
    return render(request, 'academics/course_form.html', {
        'form': form,
        'title': 'Add Course',
        'departments': _dept_suggestions(),
        'faculties': _faculty_suggestions(),
    })


@login_required
def course_detail(request, pk):
    course = get_object_or_404(Course.objects.filter(_visible_group_filter(request.user)), pk=pk)
    can_edit = course.owner_id == request.user.id or is_admin_user(request.user)
    subjects = course.subjects.filter(Q(owner=request.user) | Q(owner__isnull=True))
    return render(request, 'academics/course_detail.html', {
        'course': course,
        'can_edit': can_edit,
        'subjects': subjects,
    })


@login_required
def course_edit(request, pk):
    course = get_object_or_404(Course, pk=pk)
    if course.owner_id != request.user.id and not is_admin_user(request.user):
        raise PermissionDenied('You can only edit courses you added.')
    if request.method == 'POST':
        form = CourseForm(request.POST, instance=course)
        if form.is_valid():
            obj = form.save(commit=False)
            if obj.department_name:
                dept = Department.objects.filter(name__iexact=obj.department_name.strip()).first()
                if dept:
                    obj.department = dept
            obj.save()
            messages.success(request, 'Course updated successfully.')
            return redirect('academics:course_detail', pk=course.pk)
        add_error_messages(request, form)
    else:
        form = CourseForm(instance=course)
    return render(request, 'academics/course_form.html', {
        'form': form,
        'title': 'Edit Course',
        'course': course,
        'departments': _dept_suggestions(),
        'faculties': _faculty_suggestions(),
    })


@login_required
@require_POST
def course_delete(request, pk):
    course = get_object_or_404(Course, pk=pk)
    if course.owner_id != request.user.id and not is_admin_user(request.user):
        raise PermissionDenied('You can only delete courses you added.')
    name = course.course_name
    course.delete()
    messages.success(request, f'Course "{name}" deleted.')
    return redirect('academics:course_list')


# ---------------------------------------------------------------------------
# ATTENDANCE
# ---------------------------------------------------------------------------
def _compute_attendance_summary(records):
    by_subject = defaultdict(lambda: {'total': 0, 'present': 0, 'absent': 0, 'late': 0, 'excused': 0})
    overall = {'total': 0, 'present': 0, 'absent': 0, 'late': 0, 'excused': 0}
    for r in records:
        st = r.status.lower()
        overall['total'] += 1
        overall[st] += 1
        s = by_subject[r.subject_name]
        s['total'] += 1
        s[st] += 1

    def pct(bucket):
        if bucket['total'] == 0:
            return None
        effective_present = bucket['present'] + bucket['late'] + bucket['excused']
        return round((effective_present / bucket['total']) * 100, 1)

    overall['percentage'] = pct(overall)
    threshold = settings.LOW_ATTENDANCE_THRESHOLD
    subject_rows = []
    for name in sorted(by_subject.keys()):
        b = by_subject[name]
        p = pct(b)
        subject_rows.append({
            'subject': name,
            'total': b['total'],
            'present': b['present'] + b['late'] + b['excused'],
            'absent': b['absent'],
            'late': b['late'],
            'excused': b['excused'],
            'percentage': p,
            'is_low': (p is not None and p < threshold),
        })
    return overall, subject_rows


@login_required
def attendance_list(request):
    all_records = Attendance.objects.filter(student=request.user)
    overall, subject_rows = _compute_attendance_summary(all_records)

    qs = all_records
    subject = request.GET.get('subject', '').strip()
    date_filter = request.GET.get('date', '').strip()
    month_filter = request.GET.get('month', '').strip()
    status_filter = request.GET.get('status', '').strip()
    if subject:
        qs = qs.filter(subject_name__icontains=subject)
    if date_filter:
        qs = qs.filter(date=date_filter)
    if month_filter and len(month_filter) == 7:
        try:
            y, m = month_filter.split('-')
            qs = qs.filter(date__year=int(y), date__month=int(m))
        except ValueError:
            pass
    if status_filter:
        qs = qs.filter(status=status_filter)

    subjects = sorted(set(all_records.values_list('subject_name', flat=True)))
    page_obj = _paginate(request, qs, 15)
    low_subjects = [s for s in subject_rows if s['is_low']]

    return render(request, 'academics/attendance_list.html', {
        'page_obj': page_obj,
        'overall': overall,
        'subject_rows': subject_rows,
        'low_subjects': low_subjects,
        'threshold': settings.LOW_ATTENDANCE_THRESHOLD,
        'subjects': subjects,
        'subject_filter': subject,
        'date_filter': date_filter,
        'month_filter': month_filter,
        'status_filter': status_filter,
    })


@login_required
def attendance_calendar(request):
    today = timezone.localdate()
    try:
        year = int(request.GET.get('year', today.year))
        month = int(request.GET.get('month', today.month))
        if not (1 <= month <= 12):
            raise ValueError
    except ValueError:
        year, month = today.year, today.month

    records = Attendance.objects.filter(student=request.user, date__year=year, date__month=month)
    by_day = defaultdict(list)
    for r in records:
        by_day[r.date.day].append(r)

    cal = calendar.Calendar(firstweekday=0)
    weeks = []
    for week in cal.monthdayscalendar(year, month):
        week_cells = []
        for day_num in week:
            if day_num == 0:
                week_cells.append(None)
            else:
                recs = by_day.get(day_num, [])
                present_ct = sum(1 for x in recs if x.status in ('Present', 'Late', 'Excused'))
                absent_ct = sum(1 for x in recs if x.status == 'Absent')
                week_cells.append({
                    'day': day_num,
                    'date_str': f'{year:04d}-{month:02d}-{day_num:02d}',
                    'records': recs,
                    'present_count': present_ct,
                    'absent_count': absent_ct,
                    'is_today': (year == today.year and month == today.month and day_num == today.day),
                })
        weeks.append(week_cells)

    prev_month_date = date(year, month, 1) - timedelta(days=1)
    next_month_date = (date(year, month, 28) + timedelta(days=5)).replace(day=1)

    return render(request, 'academics/attendance_calendar.html', {
        'weeks': weeks,
        'year': year,
        'month': month,
        'month_name': calendar.month_name[month],
        'prev_year': prev_month_date.year,
        'prev_month': prev_month_date.month,
        'next_year': next_month_date.year,
        'next_month': next_month_date.month,
        'total_month_records': records.count(),
    })


@login_required
def attendance_create(request):
    if request.method == 'POST':
        form = AttendanceForm(request.POST)
        if form.is_valid():
            rec = form.save(commit=False)
            rec.student = request.user
            rec.save()
            # Trigger low-attendance alert if subject drops below threshold
            if rec.status == 'Absent':
                subj_recs = Attendance.objects.filter(student=request.user, subject_name=rec.subject_name)
                _, rows = _compute_attendance_summary(subj_recs)
                if rows and rows[0]['is_low']:
                    notify_user(
                        request.user,
                        f'Low Attendance Alert: {rec.subject_name}',
                        f'Your attendance in {rec.subject_name} is {rows[0]["percentage"]}% (below {settings.LOW_ATTENDANCE_THRESHOLD}%).',
                        category='attendance',
                        link='/academics/attendance/',
                    )
            messages.success(request, 'Attendance record saved.')
            return redirect('academics:attendance_list')
        add_error_messages(request, form)
    else:
        initial = {}
        if request.GET.get('date'):
            initial['date'] = request.GET['date']
        form = AttendanceForm(initial=initial)
    return render(request, 'academics/attendance_form.html', {
        'form': form,
        'title': 'Add Attendance Record',
        'subjects': _subject_suggestions(request.user),
    })


@login_required
def attendance_edit(request, pk):
    rec = get_object_or_404(Attendance, pk=pk, student=request.user)
    if request.method == 'POST':
        form = AttendanceForm(request.POST, instance=rec)
        if form.is_valid():
            form.save()
            messages.success(request, 'Attendance record updated.')
            return redirect('academics:attendance_list')
        add_error_messages(request, form)
    else:
        form = AttendanceForm(instance=rec)
    return render(request, 'academics/attendance_form.html', {
        'form': form,
        'title': 'Edit Attendance Record',
        'record': rec,
        'subjects': _subject_suggestions(request.user),
    })


@login_required
@require_POST
def attendance_delete(request, pk):
    rec = get_object_or_404(Attendance, pk=pk, student=request.user)
    rec.delete()
    messages.success(request, 'Attendance record deleted.')
    return redirect('academics:attendance_list')


# ---------------------------------------------------------------------------
# TIMETABLE
# ---------------------------------------------------------------------------
DAYS_ORDER = ['Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday', 'Sunday']


@login_required
def timetable_list(request):
    day_filter = request.GET.get('day', '').strip()
    view_mode = request.GET.get('view', 'weekly')
    today_name = timezone.localdate().strftime('%A')

    qs = Timetable.objects.filter(_visible_group_filter(request.user))
    if view_mode == 'daily':
        active_day = day_filter if day_filter in DAYS_ORDER else today_name
        qs = qs.filter(day=active_day)
    elif day_filter in DAYS_ORDER:
        qs = qs.filter(day=day_filter)

    entries = list(qs.order_by('start_time'))
    grouped = defaultdict(list)
    for e in entries:
        grouped[e.day].append(e)

    days_data = []
    target_days = [day_filter] if (day_filter in DAYS_ORDER) else ([today_name] if view_mode == 'daily' else DAYS_ORDER)
    for d in target_days:
        days_data.append({
            'day': d,
            'is_today': d == today_name,
            'entries': grouped.get(d, []),
        })

    return render(request, 'academics/timetable_list.html', {
        'days_data': days_data,
        'days_order': DAYS_ORDER,
        'day_filter': day_filter,
        'view_mode': view_mode,
        'today_name': today_name,
        'total_count': len(entries),
    })


@login_required
def timetable_create(request):
    if request.method == 'POST':
        form = TimetableForm(request.POST)
        if form.is_valid():
            entry = form.save(commit=False)
            entry.owner = request.user
            entry.save()
            messages.success(request, 'Timetable entry added.')
            return redirect('academics:timetable_list')
        add_error_messages(request, form)
    else:
        profile = get_student_profile(request.user)
        initial = {'day': request.GET.get('day') or timezone.localdate().strftime('%A')}
        if profile:
            initial['semester'] = profile.semester
        form = TimetableForm(initial=initial)
    return render(request, 'academics/timetable_form.html', {
        'form': form,
        'title': 'Add Timetable Entry',
        'subjects': _subject_suggestions(request.user),
        'faculties': _faculty_suggestions(),
    })


@login_required
def timetable_edit(request, pk):
    entry = get_object_or_404(Timetable, pk=pk)
    if entry.owner_id != request.user.id and not is_admin_user(request.user):
        raise PermissionDenied('You can only edit timetable entries you added.')
    if request.method == 'POST':
        form = TimetableForm(request.POST, instance=entry)
        if form.is_valid():
            form.save()
            messages.success(request, 'Timetable entry updated.')
            return redirect('academics:timetable_list')
        add_error_messages(request, form)
    else:
        form = TimetableForm(instance=entry)
    return render(request, 'academics/timetable_form.html', {
        'form': form,
        'title': 'Edit Timetable Entry',
        'entry': entry,
        'subjects': _subject_suggestions(request.user),
        'faculties': _faculty_suggestions(),
    })


@login_required
@require_POST
def timetable_delete(request, pk):
    entry = get_object_or_404(Timetable, pk=pk)
    if entry.owner_id != request.user.id and not is_admin_user(request.user):
        raise PermissionDenied('You can only delete timetable entries you added.')
    entry.delete()
    messages.success(request, 'Timetable entry deleted.')
    return redirect('academics:timetable_list')


# ---------------------------------------------------------------------------
# ASSIGNMENTS
# ---------------------------------------------------------------------------
@login_required
def assignment_list(request):
    qs = Assignment.objects.filter(_visible_group_filter(request.user)).prefetch_related('submissions')
    q = request.GET.get('q', '').strip()
    subject = request.GET.get('subject', '').strip()
    status_filter = request.GET.get('status', '').strip()

    if q:
        qs = qs.filter(Q(title__icontains=q) | Q(subject_name__icontains=q) | Q(faculty_name__icontains=q))
    if subject:
        qs = qs.filter(subject_name__icontains=subject)

    all_subjects = sorted(set(Assignment.objects.filter(_visible_group_filter(request.user)).values_list('subject_name', flat=True)))

    items = []
    counts = {'Pending': 0, 'Submitted': 0, 'Evaluated': 0, 'Overdue': 0}
    for a in qs:
        sub = next((s for s in a.submissions.all() if s.student_id == request.user.id), None)
        if sub:
            st = 'Evaluated' if sub.is_evaluated else 'Submitted'
        elif a.due_date < timezone.localdate():
            st = 'Overdue'
        else:
            st = 'Pending'
        counts[st] += 1
        if status_filter and st != status_filter:
            continue
        items.append({'assignment': a, 'submission': sub, 'status': st})

    page_obj = _paginate(request, items, 10)
    return render(request, 'academics/assignment_list.html', {
        'page_obj': page_obj,
        'counts': counts,
        'q': q,
        'subject': subject,
        'status_filter': status_filter,
        'subjects': all_subjects,
    })


@login_required
def assignment_create(request):
    if request.method == 'POST':
        form = AssignmentForm(request.POST, request.FILES)
        if form.is_valid():
            a = form.save(commit=False)
            a.owner = request.user
            profile = get_student_profile(request.user)
            if profile:
                a.semester = profile.semester
                a.department = profile.department
            a.save()
            messages.success(request, f'Assignment "{a.title}" added.')
            return redirect('academics:assignment_list')
        add_error_messages(request, form)
    else:
        form = AssignmentForm()
    return render(request, 'academics/assignment_form.html', {
        'form': form,
        'title': 'Add Assignment',
        'subjects': _subject_suggestions(request.user),
        'faculties': _faculty_suggestions(),
    })


@login_required
def assignment_detail(request, pk):
    assignment = get_object_or_404(Assignment.objects.filter(_visible_group_filter(request.user)), pk=pk)
    submission = AssignmentSubmission.objects.filter(assignment=assignment, student=request.user).first()
    status = assignment.status_for_student(request.user)
    can_edit = assignment.owner_id == request.user.id or is_admin_user(request.user)
    return render(request, 'academics/assignment_detail.html', {
        'assignment': assignment,
        'submission': submission,
        'status': status,
        'can_edit': can_edit,
    })


@login_required
def assignment_edit(request, pk):
    assignment = get_object_or_404(Assignment, pk=pk)
    if assignment.owner_id != request.user.id and not is_admin_user(request.user):
        raise PermissionDenied('You can only edit assignments you added.')
    if request.method == 'POST':
        form = AssignmentForm(request.POST, request.FILES, instance=assignment)
        if form.is_valid():
            form.save()
            messages.success(request, 'Assignment updated.')
            return redirect('academics:assignment_detail', pk=assignment.pk)
        add_error_messages(request, form)
    else:
        form = AssignmentForm(instance=assignment)
    return render(request, 'academics/assignment_form.html', {
        'form': form,
        'title': 'Edit Assignment',
        'assignment': assignment,
        'subjects': _subject_suggestions(request.user),
        'faculties': _faculty_suggestions(),
    })


@login_required
@require_POST
def assignment_delete(request, pk):
    assignment = get_object_or_404(Assignment, pk=pk)
    if assignment.owner_id != request.user.id and not is_admin_user(request.user):
        raise PermissionDenied('You can only delete assignments you added.')
    assignment.delete()
    messages.success(request, 'Assignment deleted.')
    return redirect('academics:assignment_list')


@login_required
def assignment_submit(request, pk):
    assignment = get_object_or_404(Assignment.objects.filter(_visible_group_filter(request.user)), pk=pk)
    existing = AssignmentSubmission.objects.filter(assignment=assignment, student=request.user).first()
    if existing and not assignment.allow_resubmission and not is_admin_user(request.user):
        messages.warning(request, 'Resubmission is not permitted for this assignment.')
        return redirect('academics:assignment_detail', pk=assignment.pk)
    if request.method == 'POST':
        form = AssignmentSubmissionForm(request.POST, request.FILES, instance=existing)
        if form.is_valid():
            sub = form.save(commit=False)
            sub.assignment = assignment
            sub.student = request.user
            if existing and existing.is_evaluated:
                sub.is_evaluated = False
            sub.save()
            messages.success(request, 'Assignment submitted successfully.' if not existing else 'Submission updated successfully.')
            return redirect('academics:assignment_detail', pk=assignment.pk)
        add_error_messages(request, form)
    else:
        form = AssignmentSubmissionForm(instance=existing)
    return render(request, 'academics/assignment_submit.html', {
        'form': form,
        'assignment': assignment,
        'existing': existing,
    })


@login_required
def assignment_attachment_download(request, pk):
    assignment = get_object_or_404(Assignment.objects.filter(_visible_group_filter(request.user)), pk=pk)
    return serve_protected_file(assignment.attachment)


@login_required
def submission_file_download(request, pk):
    sub = get_object_or_404(AssignmentSubmission, pk=pk)
    if sub.student_id != request.user.id and not is_admin_user(request.user):
        raise PermissionDenied('You are not authorized to download this submission.')
    return serve_protected_file(sub.uploaded_file)


# ---------------------------------------------------------------------------
# STUDY MATERIALS
# ---------------------------------------------------------------------------
def _visible_materials_filter(user):
    profile = get_student_profile(user)
    shared = Q(is_shared=True)
    if profile:
        if profile.department_id:
            shared &= (Q(department__isnull=True) | Q(department_id=profile.department_id))
        else:
            shared &= Q(department__isnull=True)
        if profile.semester:
            shared &= (Q(semester='') | Q(semester=profile.semester))
    return Q(uploaded_by=user) | shared


@login_required
def material_list(request):
    qs = StudyMaterial.objects.filter(_visible_materials_filter(request.user))
    q = request.GET.get('q', '').strip()
    subject = request.GET.get('subject', '').strip()
    file_type = request.GET.get('file_type', '').strip()
    if q:
        qs = qs.filter(Q(title__icontains=q) | Q(subject_name__icontains=q) | Q(description__icontains=q))
    if subject:
        qs = qs.filter(subject_name__icontains=subject)
    if file_type:
        qs = qs.filter(file_type=file_type)
    subjects = sorted(set(StudyMaterial.objects.filter(_visible_materials_filter(request.user)).values_list('subject_name', flat=True)))
    page_obj = _paginate(request, qs, 12)
    return render(request, 'academics/material_list.html', {
        'page_obj': page_obj,
        'q': q,
        'subject': subject,
        'file_type': file_type,
        'subjects': subjects,
        'file_types': StudyMaterial.FILE_TYPE_CHOICES,
    })


@login_required
def material_create(request):
    if request.method == 'POST':
        form = StudyMaterialForm(request.POST, request.FILES)
        if form.is_valid():
            mat = form.save(commit=False)
            mat.uploaded_by = request.user
            profile = get_student_profile(request.user)
            if profile and not mat.semester:
                mat.semester = profile.semester
            if profile:
                mat.department = profile.department
            mat.is_shared = False
            mat.save()
            messages.success(request, 'Study material uploaded successfully.')
            return redirect('academics:material_list')
        add_error_messages(request, form)
    else:
        profile = get_student_profile(request.user)
        form = StudyMaterialForm(initial={'semester': profile.semester if profile else ''})
    return render(request, 'academics/material_form.html', {
        'form': form,
        'title': 'Upload Study Material',
        'subjects': _subject_suggestions(request.user),
    })


@login_required
def material_download(request, pk):
    mat = get_object_or_404(StudyMaterial.objects.filter(_visible_materials_filter(request.user)), pk=pk)
    return serve_protected_file(mat.file)


@login_required
@require_POST
def material_delete(request, pk):
    mat = get_object_or_404(StudyMaterial, pk=pk)
    if mat.uploaded_by_id != request.user.id and not is_admin_user(request.user):
        raise PermissionDenied('You can only delete materials you uploaded.')
    mat.delete()
    messages.success(request, 'Study material deleted.')
    return redirect('academics:material_list')


# ---------------------------------------------------------------------------
# EXAMINATIONS
# ---------------------------------------------------------------------------
@login_required
def exam_list(request):
    qs = Examination.objects.filter(_visible_group_filter(request.user))
    q = request.GET.get('q', '').strip()
    exam_type = request.GET.get('exam_type', '').strip()
    timing = request.GET.get('timing', '').strip()
    today = timezone.localdate()

    if q:
        qs = qs.filter(Q(exam_name__icontains=q) | Q(subject_name__icontains=q) | Q(subject_code__icontains=q) | Q(exam_hall__icontains=q))
    if exam_type:
        qs = qs.filter(exam_type=exam_type)
    if timing == 'upcoming':
        qs = qs.filter(exam_date__gte=today)
    elif timing == 'completed':
        qs = qs.filter(exam_date__lt=today)

    upcoming_count = Examination.objects.filter(_visible_group_filter(request.user), exam_date__gte=today).count()
    completed_count = Examination.objects.filter(_visible_group_filter(request.user), exam_date__lt=today).count()
    next_exam = Examination.objects.filter(_visible_group_filter(request.user), exam_date__gte=today).order_by('exam_date', 'start_time').first()
    page_obj = _paginate(request, qs, 12)
    return render(request, 'academics/exam_list.html', {
        'page_obj': page_obj,
        'q': q,
        'exam_type': exam_type,
        'timing': timing,
        'exam_types': Examination.EXAM_TYPE_CHOICES,
        'upcoming_count': upcoming_count,
        'completed_count': completed_count,
        'next_exam': next_exam,
    })


@login_required
def exam_create(request):
    if request.method == 'POST':
        form = ExaminationForm(request.POST)
        if form.is_valid():
            exam = form.save(commit=False)
            exam.owner = request.user
            profile = get_student_profile(request.user)
            if profile and not exam.semester:
                exam.semester = profile.semester
            exam.save()
            messages.success(request, 'Examination added to your schedule.')
            return redirect('academics:exam_list')
        add_error_messages(request, form)
    else:
        profile = get_student_profile(request.user)
        form = ExaminationForm(initial={'semester': profile.semester if profile else ''})
    return render(request, 'academics/exam_form.html', {
        'form': form,
        'title': 'Add Examination',
        'subjects': _subject_suggestions(request.user),
    })


@login_required
def exam_edit(request, pk):
    exam = get_object_or_404(Examination, pk=pk)
    if exam.owner_id != request.user.id and not is_admin_user(request.user):
        raise PermissionDenied('You can only edit examinations you added.')
    if request.method == 'POST':
        form = ExaminationForm(request.POST, instance=exam)
        if form.is_valid():
            form.save()
            messages.success(request, 'Examination updated.')
            return redirect('academics:exam_list')
        add_error_messages(request, form)
    else:
        form = ExaminationForm(instance=exam)
    return render(request, 'academics/exam_form.html', {
        'form': form,
        'title': 'Edit Examination',
        'exam': exam,
        'subjects': _subject_suggestions(request.user),
    })


@login_required
@require_POST
def exam_delete(request, pk):
    exam = get_object_or_404(Examination, pk=pk)
    if exam.owner_id != request.user.id and not is_admin_user(request.user):
        raise PermissionDenied('You can only delete examinations you added.')
    exam.delete()
    messages.success(request, 'Examination deleted.')
    return redirect('academics:exam_list')


@login_required
def exam_timetable_download(request):
    qs = Examination.objects.filter(_visible_group_filter(request.user)).order_by('exam_date', 'start_time')
    response = HttpResponse(content_type='text/csv')
    response['Content-Disposition'] = 'attachment; filename="examination_timetable.csv"'
    writer = csv.writer(response)
    writer.writerow(['Exam Name', 'Type', 'Subject', 'Subject Code', 'Date', 'Start Time', 'End Time', 'Exam Hall', 'Max Marks', 'Instructions'])
    for e in qs:
        writer.writerow([e.exam_name, e.exam_type, e.subject_name, e.subject_code, e.exam_date, e.start_time, e.end_time, e.exam_hall, e.max_marks, e.instructions])
    return response


# ---------------------------------------------------------------------------
# RESULTS & GRADES
# ---------------------------------------------------------------------------
@login_required
def result_list(request):
    all_results = Result.objects.filter(student=request.user)
    semester_filter = request.GET.get('semester', '').strip()
    qs = all_results.filter(semester=semester_filter) if semester_filter else all_results

    semesters = sorted(set(all_results.values_list('semester', flat=True)), key=lambda s: (int(s) if s.isdigit() else 99, s))
    semester_summaries = []
    for sem in semesters:
        sem_qs = [r for r in all_results if r.semester == sem]
        sgpa = Result.calculate_gpa(sem_qs)
        avg_pct = round(sum((float(r.percentage) for r in sem_qs), 0.0) / len(sem_qs), 1) if sem_qs else 0.0
        semester_summaries.append({
            'semester': sem,
            'count': len(sem_qs),
            'sgpa': sgpa,
            'avg_percentage': avg_pct,
        })

    cgpa = Result.calculate_gpa(all_results)
    current_sgpa = Result.calculate_gpa(qs) if semester_filter else (semester_summaries[-1]['sgpa'] if semester_summaries else None)
    grading_configured = AcademicGradingConfiguration.objects.exists()
    grading_bands = AcademicGradingConfiguration.objects.all()

    return render(request, 'academics/result_list.html', {
        'results': qs,
        'all_count': all_results.count(),
        'semesters': semesters,
        'semester_filter': semester_filter,
        'semester_summaries': semester_summaries,
        'cgpa': cgpa,
        'current_sgpa': current_sgpa,
        'grading_configured': grading_configured,
        'grading_bands': grading_bands,
    })


@login_required
def result_create(request):
    if request.method == 'POST':
        form = ResultForm(request.POST)
        if form.is_valid():
            res = form.save(commit=False)
            res.student = request.user
            res.save()
            messages.success(request, f'Result for "{res.subject_name}" saved.')
            return redirect('academics:result_list')
        add_error_messages(request, form)
    else:
        profile = get_student_profile(request.user)
        form = ResultForm(initial={'semester': profile.semester if profile else '1'})
    return render(request, 'academics/result_form.html', {
        'form': form,
        'title': 'Add Result',
        'subjects': _subject_suggestions(request.user),
        'grading_configured': AcademicGradingConfiguration.objects.exists(),
    })


@login_required
def result_edit(request, pk):
    res = get_object_or_404(Result, pk=pk, student=request.user)
    if request.method == 'POST':
        form = ResultForm(request.POST, instance=res)
        if form.is_valid():
            form.save()
            messages.success(request, 'Result updated.')
            return redirect('academics:result_list')
        add_error_messages(request, form)
    else:
        form = ResultForm(instance=res)
    return render(request, 'academics/result_form.html', {
        'form': form,
        'title': 'Edit Result',
        'result': res,
        'subjects': _subject_suggestions(request.user),
        'grading_configured': AcademicGradingConfiguration.objects.exists(),
    })


@login_required
@require_POST
def result_delete(request, pk):
    res = get_object_or_404(Result, pk=pk, student=request.user)
    res.delete()
    messages.success(request, 'Result deleted.')
    return redirect('academics:result_list')


@login_required
def marksheet_view(request):
    semester_filter = request.GET.get('semester', '').strip()
    qs = Result.objects.filter(student=request.user)
    if semester_filter:
        qs = qs.filter(semester=semester_filter)
    profile = get_student_profile(request.user)
    total_obtained = sum((r.total_marks for r in qs), Decimal('0.00'))
    total_max = sum((r.max_total_marks for r in qs), Decimal('0.00'))
    overall_pct = round((total_obtained / total_max) * 100, 2) if total_max > 0 else None
    sgpa = Result.calculate_gpa(qs)
    return render(request, 'academics/marksheet.html', {
        'results': qs,
        'profile': profile,
        'semester_filter': semester_filter,
        'total_obtained': total_obtained,
        'total_max': total_max,
        'overall_pct': overall_pct,
        'sgpa': sgpa,
        'generated_at': timezone.now(),
    })
