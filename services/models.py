import os
import uuid
from decimal import Decimal

from django.conf import settings
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models
from django.utils import timezone

from accounts.models import Department
from accounts.utils import validate_document_file


def leave_doc_path(instance, filename):
    ext = os.path.splitext(filename)[1].lower()
    return f'leaves/user_{instance.student_id}_{uuid.uuid4().hex[:10]}{ext}'


def event_cert_path(instance, filename):
    ext = os.path.splitext(filename)[1].lower()
    return f'certificates/user_{instance.student_id}_{uuid.uuid4().hex[:10]}{ext}'


class FeeRecord(models.Model):
    CATEGORY_CHOICES = [
        ('Tuition', 'Tuition Fee'),
        ('Examination', 'Examination Fee'),
        ('Hostel', 'Hostel Fee'),
        ('Transport', 'Transport Fee'),
        ('Library', 'Library Fee'),
        ('Lab', 'Laboratory Fee'),
        ('Miscellaneous', 'Miscellaneous'),
    ]
    STATUS_CHOICES = [
        ('Pending', 'Pending'),
        ('Partial', 'Partially Paid'),
        ('Paid', 'Paid'),
        ('Overdue', 'Overdue'),
    ]

    student = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='fee_records',
    )
    title = models.CharField(max_length=180)
    category = models.CharField(max_length=30, choices=CATEGORY_CHOICES, default='Tuition')
    semester = models.CharField(max_length=10, blank=True, default='')
    total_amount = models.DecimalField(
        max_digits=10, decimal_places=2,
        validators=[MinValueValidator(Decimal('0.00'))],
    )
    paid_amount = models.DecimalField(
        max_digits=10, decimal_places=2, default=Decimal('0.00'),
        validators=[MinValueValidator(Decimal('0.00'))],
    )
    due_date = models.DateField(null=True, blank=True)
    status = models.CharField(max_length=15, choices=STATUS_CHOICES, default='Pending')
    notes = models.TextField(blank=True, default='')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['due_date', '-created_at']

    def __str__(self):
        return f'{self.student.username} - {self.title}'

    @property
    def pending_amount(self):
        return max(Decimal('0.00'), (self.total_amount or Decimal('0.00')) - (self.paid_amount or Decimal('0.00')))

    def refresh_status(self, save=True):
        total_paid = sum((p.amount_paid for p in self.payments.all()), Decimal('0.00'))
        if self.payments.exists():
            self.paid_amount = total_paid
        if self.paid_amount >= self.total_amount and self.total_amount > 0:
            self.status = 'Paid'
        elif self.due_date and self.due_date < timezone.localdate() and self.pending_amount > 0:
            self.status = 'Overdue'
        elif self.paid_amount > 0:
            self.status = 'Partial'
        else:
            self.status = 'Pending'
        if save:
            self.save(update_fields=['paid_amount', 'status', 'updated_at'])

    def save(self, *args, **kwargs):
        if self.paid_amount >= self.total_amount and self.total_amount > 0:
            self.status = 'Paid'
        elif self.due_date and self.due_date < timezone.localdate() and self.pending_amount > 0:
            self.status = 'Overdue'
        elif self.paid_amount > 0:
            self.status = 'Partial'
        else:
            self.status = 'Pending'
        super().save(*args, **kwargs)


class PaymentRecord(models.Model):
    METHOD_CHOICES = [
        ('Bank Transfer', 'Bank Transfer'),
        ('UPI', 'UPI'),
        ('Card', 'Card'),
        ('Cash', 'Cash'),
        ('Cheque', 'Cheque'),
        ('DD', 'Demand Draft'),
        ('Other', 'Other'),
    ]

    fee_record = models.ForeignKey(
        FeeRecord,
        on_delete=models.CASCADE,
        related_name='payments',
    )
    student = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='payment_records',
    )
    amount_paid = models.DecimalField(
        max_digits=10, decimal_places=2,
        validators=[MinValueValidator(Decimal('0.01'))],
    )
    payment_date = models.DateField(default=timezone.localdate)
    payment_method = models.CharField(max_length=30, choices=METHOD_CHOICES, default='Bank Transfer')
    transaction_reference = models.CharField(max_length=100, blank=True, default='')
    receipt_number = models.CharField(max_length=60, unique=True)
    notes = models.CharField(max_length=255, blank=True, default='')
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-payment_date', '-created_at']

    def save(self, *args, **kwargs):
        if not self.receipt_number:
            self.receipt_number = f'RCP-{timezone.now().strftime("%Y%m%d")}-{uuid.uuid4().hex[:6].upper()}'
        super().save(*args, **kwargs)
        self.fee_record.refresh_status()

    def delete(self, *args, **kwargs):
        fee = self.fee_record
        super().delete(*args, **kwargs)
        if fee.payments.exists():
            fee.refresh_status()
        else:
            fee.paid_amount = Decimal('0.00')
            fee.save()

    def __str__(self):
        return f'{self.receipt_number} - {self.amount_paid}'


class LibraryBook(models.Model):
    title = models.CharField(max_length=220, db_index=True)
    author = models.CharField(max_length=180, db_index=True)
    isbn = models.CharField(max_length=40, blank=True, default='', db_index=True)
    category = models.CharField(max_length=100, blank=True, default='', db_index=True)
    publisher = models.CharField(max_length=150, blank=True, default='')
    shelf_location = models.CharField(max_length=60, blank=True, default='')
    total_copies = models.PositiveIntegerField(default=1)
    available_copies = models.PositiveIntegerField(default=1)
    description = models.TextField(blank=True, default='')
    added_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='books_added',
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['title']

    def __str__(self):
        return f'{self.title} by {self.author}'

    @property
    def is_available(self):
        return self.available_copies > 0


class BookIssue(models.Model):
    STATUS_CHOICES = [
        ('Issued', 'Issued'),
        ('Returned', 'Returned'),
        ('Overdue', 'Overdue'),
    ]

    book = models.ForeignKey(
        LibraryBook,
        on_delete=models.CASCADE,
        related_name='issues',
    )
    student = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='book_issues',
    )
    issue_date = models.DateField(default=timezone.localdate)
    due_date = models.DateField()
    return_date = models.DateField(null=True, blank=True)
    fine_amount = models.DecimalField(
        max_digits=8, decimal_places=2, default=Decimal('0.00'),
        validators=[MinValueValidator(Decimal('0.00'))],
    )
    fine_paid = models.BooleanField(default=False)
    status = models.CharField(max_length=15, choices=STATUS_CHOICES, default='Issued')
    remarks = models.CharField(max_length=255, blank=True, default='')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-issue_date', '-created_at']

    def save(self, *args, **kwargs):
        if self.return_date:
            self.status = 'Returned'
        elif self.due_date and self.due_date < timezone.localdate():
            self.status = 'Overdue'
        else:
            self.status = 'Issued'
        super().save(*args, **kwargs)

    @property
    def is_overdue(self):
        return not self.return_date and self.due_date < timezone.localdate()

    def __str__(self):
        return f'{self.student.username} - {self.book.title}'


class LeaveApplication(models.Model):
    LEAVE_TYPE_CHOICES = [
        ('Sick Leave', 'Sick / Medical Leave'),
        ('Personal Leave', 'Personal Leave'),
        ('Family Emergency', 'Family Emergency'),
        ('On Duty', 'On Duty (Academic / Event)'),
        ('Other', 'Other'),
    ]
    STATUS_CHOICES = [
        ('Pending', 'Pending'),
        ('Approved', 'Approved'),
        ('Rejected', 'Rejected'),
        ('Cancelled', 'Cancelled'),
    ]

    student = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='leave_applications',
    )
    leave_type = models.CharField(max_length=30, choices=LEAVE_TYPE_CHOICES, default='Personal Leave')
    start_date = models.DateField()
    end_date = models.DateField()
    reason = models.TextField()
    supporting_document = models.FileField(
        upload_to=leave_doc_path,
        blank=True,
        null=True,
        validators=[validate_document_file],
    )
    status = models.CharField(max_length=15, choices=STATUS_CHOICES, default='Pending', db_index=True)
    admin_remarks = models.TextField(blank=True, default='')
    reviewed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='reviewed_leaves',
    )
    reviewed_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-created_at']

    @property
    def total_days(self):
        if self.start_date and self.end_date:
            return max(1, (self.end_date - self.start_date).days + 1)
        return 0

    def __str__(self):
        return f'{self.student.username} - {self.leave_type} ({self.start_date})'


class CollegeEvent(models.Model):
    CATEGORY_CHOICES = [
        ('College Event', 'College Event'),
        ('Technical Symposium', 'Technical Symposium'),
        ('Workshop', 'Workshop'),
        ('Seminar', 'Seminar'),
        ('Hackathon', 'Hackathon'),
        ('Competition', 'Competition'),
        ('Cultural Event', 'Cultural Event'),
        ('Sports Activity', 'Sports Activity'),
    ]

    title = models.CharField(max_length=220)
    category = models.CharField(max_length=40, choices=CATEGORY_CHOICES, default='College Event', db_index=True)
    description = models.TextField(blank=True, default='')
    event_date = models.DateField(db_index=True)
    start_time = models.TimeField(null=True, blank=True)
    end_time = models.TimeField(null=True, blank=True)
    venue = models.CharField(max_length=150, blank=True, default='')
    organizer = models.CharField(max_length=150, blank=True, default='')
    registration_deadline = models.DateField(null=True, blank=True)
    max_participants = models.PositiveIntegerField(null=True, blank=True)
    is_active = models.BooleanField(default=True)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='created_events',
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['event_date', 'start_time']

    def __str__(self):
        return f'{self.title} ({self.event_date})'

    @property
    def registration_count(self):
        return self.registrations.exclude(status='Cancelled').count()

    @property
    def is_full(self):
        if self.max_participants:
            return self.registration_count >= self.max_participants
        return False


class EventRegistration(models.Model):
    STATUS_CHOICES = [
        ('Registered', 'Registered'),
        ('Attended', 'Attended'),
        ('Cancelled', 'Cancelled'),
    ]

    event = models.ForeignKey(
        CollegeEvent,
        on_delete=models.CASCADE,
        related_name='registrations',
    )
    student = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='event_registrations',
    )
    status = models.CharField(max_length=15, choices=STATUS_CHOICES, default='Registered')
    certificate = models.FileField(
        upload_to=event_cert_path,
        blank=True,
        null=True,
        validators=[validate_document_file],
    )
    remarks = models.CharField(max_length=255, blank=True, default='')
    registered_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-registered_at']
        constraints = [
            models.UniqueConstraint(fields=['event', 'student'], name='unique_event_student_registration')
        ]

    def __str__(self):
        return f'{self.student.username} -> {self.event.title}'


class Notification(models.Model):
    CATEGORY_CHOICES = [
        ('assignment', 'Assignment'),
        ('examination', 'Examination'),
        ('attendance', 'Attendance Alert'),
        ('fee', 'Fee Reminder'),
        ('event', 'Event'),
        ('announcement', 'Announcement'),
        ('leave', 'Leave Update'),
        ('support', 'Feedback / Support'),
        ('general', 'General'),
    ]

    recipient = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='notifications',
    )
    category = models.CharField(max_length=20, choices=CATEGORY_CHOICES, default='general', db_index=True)
    title = models.CharField(max_length=200)
    message = models.TextField()
    link = models.CharField(max_length=300, blank=True, default='')
    is_read = models.BooleanField(default=False, db_index=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']
        indexes = [models.Index(fields=['recipient', 'is_read'])]

    def __str__(self):
        return f'{self.recipient.username}: {self.title}'


class Announcement(models.Model):
    CATEGORY_CHOICES = [
        ('General', 'General College'),
        ('Academic', 'Academic'),
        ('Examination', 'Examination'),
        ('Event', 'Event'),
        ('Fee', 'Fee & Accounts'),
        ('Holiday', 'Holiday'),
        ('Department', 'Department'),
    ]

    title = models.CharField(max_length=220)
    category = models.CharField(max_length=30, choices=CATEGORY_CHOICES, default='General', db_index=True)
    content = models.TextField()
    department = models.ForeignKey(
        Department,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='announcements',
    )
    semester = models.CharField(max_length=10, blank=True, default='')
    is_pinned = models.BooleanField(default=False)
    posted_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='announcements_posted',
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-is_pinned', '-created_at']

    def __str__(self):
        return self.title


class Feedback(models.Model):
    CATEGORY_CHOICES = [
        ('Feedback', 'General Feedback'),
        ('Complaint', 'Complaint'),
        ('Technical Issue', 'Technical Issue'),
        ('Department Contact', 'Department Contact'),
        ('Suggestion', 'Suggestion'),
    ]
    STATUS_CHOICES = [
        ('Open', 'Open'),
        ('In Review', 'In Review'),
        ('Resolved', 'Resolved'),
        ('Closed', 'Closed'),
    ]

    student = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='feedbacks',
    )
    subject = models.CharField(max_length=200)
    category = models.CharField(max_length=30, choices=CATEGORY_CHOICES, default='Feedback')
    description = models.TextField()
    rating = models.PositiveSmallIntegerField(
        null=True, blank=True,
        validators=[MinValueValidator(1), MaxValueValidator(5)],
    )
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='Open', db_index=True)
    response = models.TextField(blank=True, default='')
    responded_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='feedback_responses',
    )
    responded_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return f'{self.student.username} - {self.subject}'


class SupportRequest(models.Model):
    PRIORITY_CHOICES = [
        ('Low', 'Low'),
        ('Normal', 'Normal'),
        ('High', 'High'),
        ('Urgent', 'Urgent'),
    ]
    CATEGORY_CHOICES = [
        ('Technical Issue', 'Technical Issue'),
        ('Academic Query', 'Academic Query'),
        ('Fee Issue', 'Fee Issue'),
        ('Account Help', 'Account Help'),
        ('Department Contact', 'Department Contact'),
        ('Other', 'Other'),
    ]
    STATUS_CHOICES = [
        ('Open', 'Open'),
        ('In Progress', 'In Progress'),
        ('Resolved', 'Resolved'),
        ('Closed', 'Closed'),
    ]

    student = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='support_requests',
    )
    department = models.ForeignKey(
        Department,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='support_requests',
    )
    subject = models.CharField(max_length=200)
    category = models.CharField(max_length=30, choices=CATEGORY_CHOICES, default='Technical Issue')
    priority = models.CharField(max_length=15, choices=PRIORITY_CHOICES, default='Normal')
    description = models.TextField()
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='Open', db_index=True)
    response = models.TextField(blank=True, default='')
    responded_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='support_responses',
    )
    responded_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return f'{self.student.username} - {self.subject}'
