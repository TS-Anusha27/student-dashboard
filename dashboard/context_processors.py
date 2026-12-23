from accounts.utils import get_student_profile, is_admin_user
from services.models import Notification


def global_context(request):
    if not request.user.is_authenticated:
        return {
            'unread_notifications_count': 0,
            'current_student_profile': None,
            'is_admin_user': False,
        }
    unread = Notification.objects.filter(recipient=request.user, is_read=False).count()
    return {
        'unread_notifications_count': unread,
        'current_student_profile': get_student_profile(request.user),
        'is_admin_user': is_admin_user(request.user),
    }
