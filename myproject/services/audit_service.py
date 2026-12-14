
from ATS.models import AuditLog


def log_admin_action(
    admin,
    action,
    target_type,
    target_id=None,
    description="",
    request=None
):
    """
    Create an audit log for an admin action.
    """

    ip_address = None

    if request:
        ip_address = request.META.get("REMOTE_ADDR")

    return AuditLog.objects.create(
        admin=admin,
        action=action,
        target_type=target_type,
        target_id=target_id,
        description=description,
        ip_address=ip_address
    )
