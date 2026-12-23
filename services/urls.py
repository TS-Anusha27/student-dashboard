from django.urls import path
from . import views

app_name = 'services'

urlpatterns = [
    # Fees
    path('fees/', views.fee_list, name='fee_list'),
    path('fees/add/', views.fee_create, name='fee_create'),
    path('fees/<int:pk>/edit/', views.fee_edit, name='fee_edit'),
    path('fees/<int:pk>/delete/', views.fee_delete, name='fee_delete'),
    path('fees/<int:fee_pk>/pay/', views.payment_create, name='payment_create'),
    path('payments/<int:pk>/receipt/', views.receipt_view, name='receipt_view'),

    # Library
    path('library/', views.library_list, name='library_list'),

    # Leave
    path('leave/', views.leave_list, name='leave_list'),
    path('leave/apply/', views.leave_create, name='leave_create'),
    path('leave/<int:pk>/cancel/', views.leave_cancel, name='leave_cancel'),
    path('leave/<int:pk>/document/', views.leave_document_download, name='leave_document'),

    # Events
    path('events/', views.event_list, name='event_list'),
    path('events/<int:pk>/', views.event_detail, name='event_detail'),
    path('events/<int:pk>/register/', views.event_register, name='event_register'),
    path('events/<int:pk>/cancel/', views.event_cancel_registration, name='event_cancel_registration'),
    path('registrations/<int:pk>/certificate/', views.event_upload_certificate, name='event_upload_certificate'),
    path('registrations/<int:pk>/certificate/download/', views.certificate_download, name='certificate_download'),

    # Notifications
    path('notifications/', views.notification_list, name='notification_list'),
    path('notifications/<int:pk>/read/', views.notification_mark_read, name='notification_mark_read'),
    path('notifications/read-all/', views.notification_mark_all_read, name='notification_mark_all_read'),
    path('notifications/<int:pk>/delete/', views.notification_delete, name='notification_delete'),

    # Announcements
    path('announcements/', views.announcement_list, name='announcement_list'),

    # Feedback & Support
    path('feedback/', views.feedback_list, name='feedback_list'),
    path('feedback/add/', views.feedback_create, name='feedback_create'),
    path('support/add/', views.support_create, name='support_create'),
]
