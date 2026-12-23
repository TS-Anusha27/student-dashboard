import os
from functools import wraps

from django.conf import settings
from django.contrib import messages
from django.contrib.auth.views import redirect_to_login
from django.core.exceptions import PermissionDenied, ValidationError
from django.http import FileResponse, Http404


def validate_document_file(value):
    ext = os.path.splitext(value.name)[1].lower()
    if ext not in settings.ALLOWED_DOCUMENT_EXTENSIONS:
        allowed = ', '.join(settings.ALLOWED_DOCUMENT_EXTENSIONS)
        raise ValidationError(f'Unsupported file type "{ext}". Allowed types: {allowed}')
    if value.size > settings.MAX_UPLOAD_SIZE_BYTES:
        raise ValidationError(f'File size must be under {settings.MAX_UPLOAD_SIZE_MB} MB.')


def validate_image_file(value):
    ext = os.path.splitext(value.name)[1].lower()
    if ext not in settings.ALLOWED_IMAGE_EXTENSIONS:
        allowed = ', '.join(settings.ALLOWED_IMAGE_EXTENSIONS)
        raise ValidationError(f'Unsupported image type "{ext}". Allowed types: {allowed}')
    if value.size > settings.MAX_UPLOAD_SIZE_BYTES:
        raise ValidationError(f'Image size must be under {settings.MAX_UPLOAD_SIZE_MB} MB.')


def admin_required(view_func):
    """Restrict view access to authenticated staff/superusers."""
    @wraps(view_func)
    def _wrapped(request, *args, **kwargs):
        if not request.user.is_authenticated:
            return redirect_to_login(request.get_full_path())
        if not (request.user.is_staff or request.user.is_superuser):
            raise PermissionDenied('Administrator access required.')
        return view_func(request, *args, **kwargs)
    return _wrapped


def student_or_admin_required(view_func):
    """Require authenticated user (student or admin)."""
    @wraps(view_func)
    def _wrapped(request, *args, **kwargs):
        if not request.user.is_authenticated:
            return redirect_to_login(request.get_full_path())
        return view_func(request, *args, **kwargs)
    return _wrapped


def serve_protected_file(file_field, as_attachment=True):
    """Safely serve a FileField/ImageField through Django after authorization check."""
    if not file_field or not file_field.name:
        raise Http404('No file attached.')
    try:
        file_path = file_field.path
    except Exception:
        raise Http404('File not accessible.')
    if not os.path.isfile(file_path):
        raise Http404('File not found on server.')
    filename = os.path.basename(file_path)
    return FileResponse(open(file_path, 'rb'), as_attachment=as_attachment, filename=filename)


def detect_file_type(filename):
    ext = os.path.splitext(filename or '')[1].lower()
    if ext == '.pdf':
        return 'PDF'
    if ext in ('.doc', '.docx'):
        return 'DOC'
    if ext in ('.ppt', '.pptx'):
        return 'PPT'
    if ext in ('.xls', '.xlsx', '.csv'):
        return 'Sheet'
    if ext in ('.jpg', '.jpeg', '.png', '.webp', '.gif'):
        return 'Image'
    if ext == '.txt':
        return 'Text'
    return 'Other'


def is_admin_user(user):
    return bool(user and user.is_authenticated and (user.is_staff or user.is_superuser))


def get_student_profile(user):
    return getattr(user, 'student_profile', None)


def notify_user(recipient, title, message, category='general', link=''):
    """Create a database Notification honoring recipient's preferences if applicable."""
    if not recipient:
        return None
    from services.models import Notification
    profile = get_student_profile(recipient)
    if profile:
        pref_map = {
            'assignment': profile.notify_assignments,
            'examination': profile.notify_exams,
            'attendance': profile.notify_attendance,
            'fee': profile.notify_fees,
            'event': profile.notify_events,
            'announcement': profile.notify_announcements,
        }
        if category in pref_map and not pref_map[category]:
            return None
    return Notification.objects.create(
        recipient=recipient,
        category=category,
        title=title[:200],
        message=message,
        link=link[:300],
    )


def add_error_messages(request, form):
    for field, errs in form.errors.items():
        label = 'Form' if field == '__all__' else form.fields.get(field).label or field.replace('_', ' ').title()
        for err in errs:
            messages.error(request, f'{label}: {err}')
