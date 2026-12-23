import os
import uuid

from django.conf import settings
from django.db import models

from .utils import validate_image_file


def profile_picture_path(instance, filename):
    ext = os.path.splitext(filename)[1].lower()
    return f'profiles/user_{instance.user_id}_{uuid.uuid4().hex[:8]}{ext}'


class Department(models.Model):
    name = models.CharField(max_length=150, unique=True)
    code = models.CharField(max_length=30, blank=True, default='')
    description = models.TextField(blank=True, default='')
    hod_name = models.CharField(max_length=150, blank=True, default='')
    email = models.EmailField(blank=True, default='')
    phone = models.CharField(max_length=25, blank=True, default='')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['name']

    def __str__(self):
        return f'{self.name} ({self.code})' if self.code else self.name


class Faculty(models.Model):
    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='faculty_profile',
    )
    full_name = models.CharField(max_length=150)
    employee_id = models.CharField(max_length=50, unique=True)
    email = models.EmailField(unique=True)
    phone = models.CharField(max_length=25, blank=True, default='')
    department = models.ForeignKey(
        Department,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='faculty_members',
    )
    designation = models.CharField(max_length=120, blank=True, default='')
    qualification = models.CharField(max_length=150, blank=True, default='')
    specialization = models.CharField(max_length=150, blank=True, default='')
    office_room = models.CharField(max_length=60, blank=True, default='')
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['full_name']
        verbose_name_plural = 'Faculty'

    def __str__(self):
        return f'{self.full_name} ({self.employee_id})'


class StudentProfile(models.Model):
    GENDER_CHOICES = [
        ('', 'Prefer not to say'),
        ('Male', 'Male'),
        ('Female', 'Female'),
        ('Non-Binary', 'Non-Binary'),
        ('Other', 'Other'),
    ]
    YEAR_CHOICES = [
        ('1', '1st Year'),
        ('2', '2nd Year'),
        ('3', '3rd Year'),
        ('4', '4th Year'),
        ('5', '5th Year'),
    ]
    SEMESTER_CHOICES = [
        ('1', 'Semester 1'),
        ('2', 'Semester 2'),
        ('3', 'Semester 3'),
        ('4', 'Semester 4'),
        ('5', 'Semester 5'),
        ('6', 'Semester 6'),
        ('7', 'Semester 7'),
        ('8', 'Semester 8'),
        ('9', 'Semester 9'),
        ('10', 'Semester 10'),
    ]
    STATUS_CHOICES = [
        ('Active', 'Active'),
        ('On Leave', 'On Leave'),
        ('Suspended', 'Suspended'),
        ('Graduated', 'Graduated'),
        ('Inactive', 'Inactive'),
    ]
    VISIBILITY_CHOICES = [
        ('private', 'Private (Only me and administrators)'),
        ('department', 'Department (Students in my department)'),
        ('public', 'Campus (All registered users)'),
    ]

    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='student_profile',
    )
    full_name = models.CharField(max_length=150)
    register_number = models.CharField(max_length=50, unique=True, db_index=True)
    email = models.EmailField(unique=True, db_index=True)
    phone_number = models.CharField(max_length=25)
    department = models.ForeignKey(
        Department,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='students',
    )
    department_name = models.CharField(max_length=150, blank=True, default='')
    degree_course = models.CharField(max_length=150)
    year_of_study = models.CharField(max_length=10, choices=YEAR_CHOICES, default='1')
    semester = models.CharField(max_length=10, choices=SEMESTER_CHOICES, default='1')
    date_of_birth = models.DateField(null=True, blank=True)
    gender = models.CharField(max_length=20, choices=GENDER_CHOICES, blank=True, default='')
    address = models.TextField(blank=True, default='')
    profile_picture = models.ImageField(
        upload_to=profile_picture_path,
        blank=True,
        null=True,
        validators=[validate_image_file],
    )
    admission_date = models.DateField(null=True, blank=True)
    academic_status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='Active')
    guardian_name = models.CharField(max_length=150, blank=True, default='')
    guardian_phone = models.CharField(max_length=25, blank=True, default='')
    emergency_contact = models.CharField(max_length=25, blank=True, default='')

    # Notification preferences
    notify_assignments = models.BooleanField(default=True)
    notify_exams = models.BooleanField(default=True)
    notify_attendance = models.BooleanField(default=True)
    notify_fees = models.BooleanField(default=True)
    notify_events = models.BooleanField(default=True)
    notify_announcements = models.BooleanField(default=True)

    # Privacy settings
    profile_visibility = models.CharField(max_length=20, choices=VISIBILITY_CHOICES, default='private')

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['full_name']
        indexes = [
            models.Index(fields=['register_number']),
            models.Index(fields=['semester', 'year_of_study']),
        ]

    def __str__(self):
        return f'{self.full_name} ({self.register_number})'

    @property
    def display_department(self):
        if self.department:
            return self.department.name
        return self.department_name or 'Not specified'

    @property
    def initials(self):
        parts = (self.full_name or '').strip().split()
        if not parts:
            return 'ST'
        if len(parts) == 1:
            return parts[0][:2].upper()
        return (parts[0][0] + parts[-1][0]).upper()
