from django.contrib import admin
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


@admin.register(FeeRecord)
class FeeRecordAdmin(admin.ModelAdmin):
    list_display = ('student', 'title', 'category', 'semester', 'total_amount', 'paid_amount', 'due_date', 'status')
    list_filter = ('category', 'status', 'semester')
    search_fields = ('student__username', 'title')


@admin.register(PaymentRecord)
class PaymentRecordAdmin(admin.ModelAdmin):
    list_display = ('receipt_number', 'student', 'fee_record', 'amount_paid', 'payment_date', 'payment_method')
    list_filter = ('payment_method', 'payment_date')
    search_fields = ('receipt_number', 'transaction_reference', 'student__username')


@admin.register(LibraryBook)
class LibraryBookAdmin(admin.ModelAdmin):
    list_display = ('title', 'author', 'isbn', 'category', 'total_copies', 'available_copies')
    list_filter = ('category',)
    search_fields = ('title', 'author', 'isbn')


@admin.register(BookIssue)
class BookIssueAdmin(admin.ModelAdmin):
    list_display = ('book', 'student', 'issue_date', 'due_date', 'return_date', 'fine_amount', 'status')
    list_filter = ('status', 'fine_paid')
    search_fields = ('book__title', 'student__username')


@admin.register(LeaveApplication)
class LeaveApplicationAdmin(admin.ModelAdmin):
    list_display = ('student', 'leave_type', 'start_date', 'end_date', 'status', 'created_at')
    list_filter = ('status', 'leave_type')
    search_fields = ('student__username', 'reason')


@admin.register(CollegeEvent)
class CollegeEventAdmin(admin.ModelAdmin):
    list_display = ('title', 'category', 'event_date', 'venue', 'is_active')
    list_filter = ('category', 'is_active', 'event_date')
    search_fields = ('title', 'venue', 'organizer')


@admin.register(EventRegistration)
class EventRegistrationAdmin(admin.ModelAdmin):
    list_display = ('event', 'student', 'status', 'registered_at')
    list_filter = ('status',)
    search_fields = ('event__title', 'student__username')


@admin.register(Notification)
class NotificationAdmin(admin.ModelAdmin):
    list_display = ('recipient', 'category', 'title', 'is_read', 'created_at')
    list_filter = ('category', 'is_read')
    search_fields = ('title', 'recipient__username')


@admin.register(Announcement)
class AnnouncementAdmin(admin.ModelAdmin):
    list_display = ('title', 'category', 'is_pinned', 'department', 'created_at')
    list_filter = ('category', 'is_pinned')
    search_fields = ('title', 'content')


@admin.register(Feedback)
class FeedbackAdmin(admin.ModelAdmin):
    list_display = ('student', 'subject', 'category', 'status', 'created_at')
    list_filter = ('category', 'status')
    search_fields = ('subject', 'student__username')


@admin.register(SupportRequest)
class SupportRequestAdmin(admin.ModelAdmin):
    list_display = ('student', 'subject', 'category', 'priority', 'status', 'created_at')
    list_filter = ('category', 'priority', 'status')
    search_fields = ('subject', 'student__username')
