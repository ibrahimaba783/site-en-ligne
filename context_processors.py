from .models import Notification

def notifications_non_lues(request):
    if request.user.is_authenticated and hasattr(request.user, 'role') and request.user.role == 'etudiant':
        count = Notification.objects.filter(
            destinataire=request.user,
            lue=False
        ).count()
        return {'notifications_non_lues': count}
    return {'notifications_non_lues': 0}