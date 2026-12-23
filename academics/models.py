import os
import uuid
from decimal import Decimal

from django.conf import settings
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models
from django.db.models import Sum
from django.utils import timezone

from accounts.models import Department, Faculty
from accounts.utils import detect_file_type, validate_document_file


def assignment_attachment_path(instance, filename):
    ext = os.path.splitext(filename)[1].lower()
    return f'assignments/attachments/{uuid.uuid4().hex[:12]}{ext}'


def submission_file_path(instance, filename):
    ext = os.path.splitext(filename)[1].lower()
    return f'assignments/submissions/user_{instance.student_id}_{uuid.uuid4().hex[:10]}{ext}'


def study_material_path(instance, filename):
    ext = os.path.splitext(filename)[1].lower()
    return f'materials/user_{instance.uploaded_by_id}_{uuid.uuid4().hex[:10]}{ext}'


class Course(models.Model):
    owner = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name='owned_courses',
        help_text='Null for shared/admin catalog courses; set for student-added courses.',
    )
    course_name = models.CharField(max_length=180)
    course_code = models.CharField(max_length=40, db_index=True)
    department = models.ForeignKey(
        Department,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='courses',
    )
    department_name = models.CharField(max_length=150, blank=True, default='')
    semester = models.CharField(max_length=10, default='1', db_index=True)
    credits = models.DecimalField(
        max_digits=4,
        decimal_places=1,
        default=Decimal('0.0'),
        validators=[MinValueValidator(Decimal('0.0')), MaxValueValidator(Decimal('30.0'))],
    )
    faculty = models.ForeignKey(
        Faculty,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='courses',
    )
    faculty_name = models.CharField(max_length=150, blank=True, default='')
    description = models.TextField(blank=True, default='')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['semester', 'course_code', 'course_name']
        indexes = [models.Index(fields=['owner', 'semester'])]

    def __str__(self):
        return f'{self.course_code} - {self.course_name}'

    @property
    def display_department(self):
        return self.department.name if self.department else (self.department_name or '—')

    @property
    def display_faculty(self):
        return self.faculty.full_name if self.faculty else (self.faculty_name or '—')


class Subject(models.Model):
    owner = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name='owned_subjects',
    )
    course = models.ForeignKey(
        Course,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='subjects',
    )
    department = models.ForeignKey(
        Department,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='subjects',
    )
    subject_name = models.CharField(max_length=180)
    subject_code = models.CharField(max_length=40, db_index=True)
    semester = models.CharField(max_length=10, default='1', db_index=True)
    credits = models.DecimalField(
        max_digits=4,
        decimal_places=1,
        default=Decimal('0.0'),
        validators=[MinValueValidator(Decimal('0.0')), MaxValueValidator(Decimal('20.0'))],
    )
    faculty = models.ForeignKey(
        Faculty,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='subjects',
    )
    faculty_name = models.CharField(max_length=150, blank=True, default='')
    description = models.TextField(blank=True, default='')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['semester', 'subject_code', 'subject_name']

    def __str__(self):
        return f'{self.subject_code} - {self.subject_name}'


class Attendance(models.Model):
    STATUS_CHOICES = [
        ('Present', 'Present'),
        ('Absent', 'Absent'),
        ('Late', 'Late'),
        ('Excused', 'Excused'),
    ]

    student = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='attendance_records',
    )
    course = models.ForeignKey(
        Course,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='attendance_records',
    )
    subject = models.ForeignKey(
        Subject,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='attendance_records',
    )
    subject_name = models.CharField(max_length=180, db_index=True)
    subject_code = models.CharField(max_length=40, blank=True, default='')
    date = models.DateField(default=timezone.localdate, db_index=True)
    session_number = models.PositiveSmallIntegerField(default=1)
    status = models.CharField(max_length=15, choices=STATUS_CHOICES, default='Present', db_index=True)
    remarks = models.CharField(max_length=255, blank=True, default='')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-date', '-session_number', 'subject_name']
        indexes = [
            models.Index(fields=['student', 'date']),
            models.Index(fields=['student', 'subject_name']),
        ]

    def __str__(self):
        return f'{self.student.username} - {self.subject_name} ({self.date}): {self.status}'


class Timetable(models.Model):
    DAY_CHOICES = [
        ('Monday', 'Monday'),
        ('Tuesday', 'Tuesday'),
        ('Wednesday', 'Wednesday'),
        ('Thursday', 'Thursday'),
        ('Friday', 'Friday'),
        ('Saturday', 'Saturday'),
        ('Sunday', 'Sunday'),
    ]
    SESSION_CHOICES = [
        ('Lecture', 'Lecture'),
        ('Lab', 'Lab / Practical'),
        ('Tutorial', 'Tutorial'),
        ('Seminar', 'Seminar'),
        ('Workshop', 'Workshop'),
    ]

    owner = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name='timetable_entries',
    )
    department = models.ForeignKey(
        Department,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='timetable_entries',
    )
    semester = models.CharField(max_length=10, blank=True, default='')
    subject = models.ForeignKey(
        Subject,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='timetable_entries',
    )
    subject_name = models.CharField(max_length=180)
    subject_code = models.CharField(max_length=40, blank=True, default='')
    faculty_name = models.CharField(max_length=150, blank=True, default='')
    classroom = models.CharField(max_length=80, blank=True, default='')
    day = models.CharField(max_length=15, choices=DAY_CHOICES, db_index=True)
    start_time = models.TimeField()
    end_time = models.TimeField()
    session_type = models.CharField(max_length=20, choices=SESSION_CHOICES, default='Lecture')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['day', 'start_time']
        indexes = [models.Index(fields=['owner', 'day'])]

    def __str__(self):
        return f'{self.day} {self.start_time}-{self.end_time}: {self.subject_name}'


class Assignment(models.Model):
    owner = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name='owned_assignments',
        help_text='Null for admin-assigned class assignments; set for student personal entries.',
    )
    department = models.ForeignKey(
        Department,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='assignments',
    )
    semester = models.CharField(max_length=10, blank=True, default='')
    title = models.CharField(max_length=220)
    subject = models.ForeignKey(
        Subject,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='assignments',
    )
    subject_name = models.CharField(max_length=180, db_index=True)
    description = models.TextField(blank=True, default='')
    assigned_date = models.DateField(default=timezone.localdate)
    due_date = models.DateField(db_index=True)
    faculty_name = models.CharField(max_length=150, blank=True, default='')
    max_marks = models.DecimalField(
        max_digits=6,
        decimal_places=2,
        default=Decimal('100.00'),
        validators=[MinValueValidator(Decimal('0.00'))],
    )
    attachment = models.FileField(
        upload_to=assignment_attachment_path,
        blank=True,
        null=True,
        validators=[validate_document_file],
    )
    allow_resubmission = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['due_date', '-created_at']

    def __str__(self):
        return f'{self.title} ({self.subject_name})'

    def status_for_student(self, user):
        sub = self.submissions.filter(student=user).first()
        if sub:
            if sub.is_evaluated:
                return 'Evaluated'
            return 'Submitted'
        if self.due_date < timezone.localdate():
            return 'Overdue'
        return 'Pending'


class AssignmentSubmission(models.Model):
    assignment = models.ForeignKey(
        Assignment,
        on_delete=models.CASCADE,
        related_name='submissions',
    )
    student = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='assignment_submissions',
    )
    uploaded_file = models.FileField(
        upload_to=submission_file_path,
        blank=True,
        null=True,
        validators=[validate_document_file],
    )
    notes = models.TextField(blank=True, default='')
    submitted_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    is_evaluated = models.BooleanField(default=False)
    marks_obtained = models.DecimalField(
        max_digits=6,
        decimal_places=2,
        null=True,
        blank=True,
        validators=[MinValueValidator(Decimal('0.00'))],
    )
    feedback = models.TextField(blank=True, default='')
    evaluated_at = models.DateTimeField(null=True, blank=True)
    evaluated_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='evaluated_submissions',
    )

    class Meta:
        ordering = ['-submitted_at']
        constraints = [
            models.UniqueConstraint(fields=['assignment', 'student'], name='unique_assignment_student_submission')
        ]

    def __str__(self):
        return f'{self.student.username} - {self.assignment.title}'


class StudyMaterial(models.Model):
    FILE_TYPE_CHOICES = [
        ('PDF', 'PDF'),
        ('DOC', 'DOC / DOCX'),
        ('PPT', 'PPT / PPTX'),
        ('Sheet', 'Spreadsheet'),
        ('Image', 'Image'),
        ('Text', 'Text'),
        ('Other', 'Other'),
    ]

    uploaded_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='uploaded_materials',
    )
    is_shared = models.BooleanField(
        default=False,
        help_text='Visible to students in the matching department/semester when checked by admin.',
    )
    department = models.ForeignKey(
        Department,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='study_materials',
    )
    semester = models.CharField(max_length=10, blank=True, default='')
    title = models.CharField(max_length=220)
    subject = models.ForeignKey(
        Subject,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='study_materials',
    )
    subject_name = models.CharField(max_length=180, db_index=True)
    description = models.TextField(blank=True, default='')
    file = models.FileField(upload_to=study_material_path, validators=[validate_document_file])
    file_type = models.CharField(max_length=20, choices=FILE_TYPE_CHOICES, default='Other')
    upload_date = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-upload_date']

    def save(self, *args, **kwargs):
        if self.file and self.file.name:
            self.file_type = detect_file_type(self.file.name)
        super().save(*args, **kwargs)

    def __str__(self):
        return f'{self.title} ({self.subject_name})'


class Examination(models.Model):
    EXAM_TYPE_CHOICES = [
        ('Internal', 'Internal Examination'),
        ('Model', 'Model Examination'),
        ('Semester', 'Semester Examination'),
        ('Practical', 'Practical Examination'),
    ]

    owner = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name='owned_examinations',
    )
    department = models.ForeignKey(
        Department,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='examinations',
    )
    semester = models.CharField(max_length=10, blank=True, default='')
    exam_name = models.CharField(max_length=200)
    exam_type = models.CharField(max_length=20, choices=EXAM_TYPE_CHOICES, default='Internal', db_index=True)
    subject = models.ForeignKey(
        Subject,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='examinations',
    )
    subject_name = models.CharField(max_length=180)
    subject_code = models.CharField(max_length=40, blank=True, default='')
    exam_date = models.DateField(db_index=True)
    start_time = models.TimeField()
    end_time = models.TimeField()
    exam_hall = models.CharField(max_length=100, blank=True, default='')
    max_marks = models.DecimalField(
        max_digits=6,
        decimal_places=2,
        default=Decimal('100.00'),
        validators=[MinValueValidator(Decimal('0.00'))],
    )
    instructions = models.TextField(blank=True, default='')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['exam_date', 'start_time']

    def __str__(self):
        return f'{self.exam_name} - {self.subject_name} ({self.exam_date})'

    @property
    def is_upcoming(self):
        return self.exam_date >= timezone.localdate()

    @property
    def days_remaining(self):
        delta = (self.exam_date - timezone.localdate()).days
        return delta


class AcademicGradingConfiguration(models.Model):
    """Admin-configured grading bands. No default grading rules are hardcoded."""
    grade_label = models.CharField(max_length=15, unique=True)
    min_percentage = models.DecimalField(
        max_digits=5,
        decimal_places=2,
        validators=[MinValueValidator(Decimal('0.00')), MaxValueValidator(Decimal('100.00'))],
    )
    max_percentage = models.DecimalField(
        max_digits=5,
        decimal_places=2,
        validators=[MinValueValidator(Decimal('0.00')), MaxValueValidator(Decimal('100.00'))],
    )
    grade_point = models.DecimalField(
        max_digits=4,
        decimal_places=2,
        validators=[MinValueValidator(Decimal('0.00')), MaxValueValidator(Decimal('20.00'))],
    )
    description = models.CharField(max_length=120, blank=True, default='')
    is_pass = models.BooleanField(default=True)
    order = models.PositiveSmallIntegerField(default=0)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['order', '-min_percentage']
        verbose_name = 'Grading Configuration'
        verbose_name_plural = 'Academic Grading Configurations'

    def __str__(self):
        return f'{self.grade_label} ({self.min_percentage}% - {self.max_percentage}% => {self.grade_point} GP)'

    @classmethod
    def resolve_for_percentage(cls, percentage):
        if percentage is None:
            return None
        return (
            cls.objects.filter(min_percentage__lte=percentage, max_percentage__gte=percentage)
            .order_by('-min_percentage')
            .first()
        )


class Result(models.Model):
    student = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='results',
    )
    subject = models.ForeignKey(
        Subject,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='results',
    )
    subject_name = models.CharField(max_length=180)
    subject_code = models.CharField(max_length=40, blank=True, default='')
    semester = models.CharField(max_length=10, default='1', db_index=True)
    exam_type = models.CharField(max_length=30, default='Semester', blank=True)
    internal_marks = models.DecimalField(
        max_digits=6, decimal_places=2, default=Decimal('0.00'),
        validators=[MinValueValidator(Decimal('0.00'))],
    )
    assignment_marks = models.DecimalField(
        max_digits=6, decimal_places=2, default=Decimal('0.00'),
        validators=[MinValueValidator(Decimal('0.00'))],
    )
    practical_marks = models.DecimalField(
        max_digits=6, decimal_places=2, default=Decimal('0.00'),
        validators=[MinValueValidator(Decimal('0.00'))],
    )
    theory_marks = models.DecimalField(
        max_digits=6, decimal_places=2, default=Decimal('0.00'),
        validators=[MinValueValidator(Decimal('0.00'))],
    )
    max_total_marks = models.DecimalField(
        max_digits=6, decimal_places=2, default=Decimal('100.00'),
        validators=[MinValueValidator(Decimal('1.00'))],
    )
    total_marks = models.DecimalField(max_digits=7, decimal_places=2, default=Decimal('0.00'))
    percentage = models.DecimalField(max_digits=5, decimal_places=2, default=Decimal('0.00'))
    grade = models.CharField(max_length=15, blank=True, default='')
    grade_points = models.DecimalField(
        max_digits=4, decimal_places=2, null=True, blank=True,
        validators=[MinValueValidator(Decimal('0.00')), MaxValueValidator(Decimal('20.00'))],
    )
    credits = models.DecimalField(
        max_digits=4, decimal_places=1, default=Decimal('0.0'),
        validators=[MinValueValidator(Decimal('0.0')), MaxValueValidator(Decimal('20.0'))],
    )
    remarks = models.CharField(max_length=255, blank=True, default='')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['semester', 'subject_code', 'subject_name']
        indexes = [models.Index(fields=['student', 'semester'])]

    def save(self, *args, **kwargs):
        self.total_marks = (
            (self.internal_marks or Decimal('0'))
            + (self.assignment_marks or Decimal('0'))
            + (self.practical_marks or Decimal('0'))
            + (self.theory_marks or Decimal('0'))
        )
        if self.max_total_marks and self.max_total_marks > 0:
            self.percentage = min(
                Decimal('100.00'),
                round((self.total_marks / self.max_total_marks) * Decimal('100.00'), 2),
            )
        else:
            self.percentage = Decimal('0.00')

        # Apply admin-configured grading band if present (never invent rules!)
        band = AcademicGradingConfiguration.resolve_for_percentage(self.percentage)
        if band:
            self.grade = band.grade_label
            self.grade_points = band.grade_point
        super().save(*args, **kwargs)

    def __str__(self):
        return f'{self.student.username} - {self.subject_name} (Sem {self.semester})'

    @classmethod
    def calculate_gpa(cls, queryset):
        """Calculate credit-weighted GPA from results that have credits > 0 and grade_points set."""
        weighted_sum = Decimal('0.00')
        total_credits = Decimal('0.00')
        for r in queryset:
            if r.grade_points is not None and r.credits and r.credits > 0:
                weighted_sum += r.grade_points * r.credits
                total_credits += r.credits
        if total_credits == 0:
            return None
        return round(weighted_sum / total_credits, 2)
