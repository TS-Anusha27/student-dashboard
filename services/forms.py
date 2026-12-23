from django import forms
from django.core.exceptions import ValidationError

from accounts.forms import StyledFormMixin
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


class FeeRecordForm(StyledFormMixin, forms.ModelForm):
    class Meta:
        model = FeeRecord
        fields = ['title', 'category', 'semester', 'total_amount', 'paid_amount', 'due_date', 'notes']
        widgets = {'due_date': forms.DateInput(attrs={'type': 'date'})}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._apply_widget_styles()

    def clean(self):
        cleaned = super().clean()
        total = cleaned.get('total_amount') or 0
        paid = cleaned.get('paid_amount') or 0
        if paid > total:
            self.add_error('paid_amount', 'Paid amount cannot exceed total amount.')
        return cleaned


class AdminFeeRecordForm(FeeRecordForm):
    class Meta(FeeRecordForm.Meta):
        fields = ['student', 'title', 'category', 'semester', 'total_amount', 'paid_amount', 'due_date', 'notes']


class PaymentRecordForm(StyledFormMixin, forms.ModelForm):
    class Meta:
        model = PaymentRecord
        fields = ['amount_paid', 'payment_date', 'payment_method', 'transaction_reference', 'notes']
        widgets = {'payment_date': forms.DateInput(attrs={'type': 'date'})}

    def __init__(self, *args, **kwargs):
        self.fee_record = kwargs.pop('fee_record', None)
        super().__init__(*args, **kwargs)
        self._apply_widget_styles()

    def clean_amount_paid(self):
        amount = self.cleaned_data['amount_paid']
        if self.fee_record and amount > self.fee_record.pending_amount:
            raise ValidationError(f'Payment exceeds pending balance ({self.fee_record.pending_amount}).')
        return amount


class LibraryBookForm(StyledFormMixin, forms.ModelForm):
    class Meta:
        model = LibraryBook
        fields = ['title', 'author', 'isbn', 'category', 'publisher', 'shelf_location', 'total_copies', 'available_copies', 'description']

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._apply_widget_styles()

    def clean(self):
        cleaned = super().clean()
        total = cleaned.get('total_copies') or 0
        avail = cleaned.get('available_copies') or 0
        if avail > total:
            self.add_error('available_copies', 'Available copies cannot exceed total copies.')
        return cleaned


class BookIssueForm(StyledFormMixin, forms.ModelForm):
    class Meta:
        model = BookIssue
        fields = ['book', 'student', 'issue_date', 'due_date', 'return_date', 'fine_amount', 'fine_paid', 'remarks']
        widgets = {
            'issue_date': forms.DateInput(attrs={'type': 'date'}),
            'due_date': forms.DateInput(attrs={'type': 'date'}),
            'return_date': forms.DateInput(attrs={'type': 'date'}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._apply_widget_styles()

    def clean(self):
        cleaned = super().clean()
        issue = cleaned.get('issue_date')
        due = cleaned.get('due_date')
        if issue and due and due < issue:
            self.add_error('due_date', 'Due date cannot be earlier than issue date.')
        return cleaned


class LeaveApplicationForm(StyledFormMixin, forms.ModelForm):
    class Meta:
        model = LeaveApplication
        fields = ['leave_type', 'start_date', 'end_date', 'reason', 'supporting_document']
        widgets = {
            'start_date': forms.DateInput(attrs={'type': 'date'}),
            'end_date': forms.DateInput(attrs={'type': 'date'}),
            'reason': forms.Textarea(attrs={'rows': 4}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._apply_widget_styles()

    def clean(self):
        cleaned = super().clean()
        start = cleaned.get('start_date')
        end = cleaned.get('end_date')
        if start and end and end < start:
            self.add_error('end_date', 'End date cannot be earlier than start date.')
        return cleaned


class LeaveReviewForm(StyledFormMixin, forms.ModelForm):
    class Meta:
        model = LeaveApplication
        fields = ['status', 'admin_remarks']

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._apply_widget_styles()


class CollegeEventForm(StyledFormMixin, forms.ModelForm):
    class Meta:
        model = CollegeEvent
        fields = ['title', 'category', 'description', 'event_date', 'start_time', 'end_time', 'venue', 'organizer', 'registration_deadline', 'max_participants', 'is_active']
        widgets = {
            'event_date': forms.DateInput(attrs={'type': 'date'}),
            'registration_deadline': forms.DateInput(attrs={'type': 'date'}),
            'start_time': forms.TimeInput(attrs={'type': 'time'}),
            'end_time': forms.TimeInput(attrs={'type': 'time'}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._apply_widget_styles()


class EventCertificateForm(StyledFormMixin, forms.ModelForm):
    class Meta:
        model = EventRegistration
        fields = ['certificate', 'remarks']

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._apply_widget_styles()


class AnnouncementForm(StyledFormMixin, forms.ModelForm):
    class Meta:
        model = Announcement
        fields = ['title', 'category', 'content', 'department', 'semester', 'is_pinned']

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._apply_widget_styles()


class NotificationForm(StyledFormMixin, forms.ModelForm):
    class Meta:
        model = Notification
        fields = ['recipient', 'category', 'title', 'message', 'link']

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._apply_widget_styles()


class FeedbackForm(StyledFormMixin, forms.ModelForm):
    class Meta:
        model = Feedback
        fields = ['subject', 'category', 'description', 'rating']
        widgets = {
            'rating': forms.NumberInput(attrs={'min': 1, 'max': 5, 'placeholder': '1 to 5 (optional)'}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._apply_widget_styles()


class AdminFeedbackResponseForm(StyledFormMixin, forms.ModelForm):
    class Meta:
        model = Feedback
        fields = ['status', 'response']

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._apply_widget_styles()


class SupportRequestForm(StyledFormMixin, forms.ModelForm):
    class Meta:
        model = SupportRequest
        fields = ['subject', 'category', 'priority', 'department', 'description']

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._apply_widget_styles()


class AdminSupportResponseForm(StyledFormMixin, forms.ModelForm):
    class Meta:
        model = SupportRequest
        fields = ['status', 'response']

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._apply_widget_styles()
