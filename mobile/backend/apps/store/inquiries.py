"""Contact / quote form of the website (alasfoodstuff.com) → saved, emailed to the company, pushed to the admin app."""

import logging

from django.conf import settings
from django.core.mail import EmailMessage, get_connection
from rest_framework import permissions, serializers, status
from rest_framework.response import Response
from rest_framework.views import APIView

from .models import SiteInquiry

log = logging.getLogger(__name__)


class InquirySerializer(serializers.ModelSerializer):
    website = serializers.CharField(required=False, allow_blank=True, write_only=True)  # honeypot: people leave it empty

    class Meta:
        model = SiteInquiry
        fields = ["company", "name", "phone", "email", "product", "quantity", "message", "locale", "website"]
        extra_kwargs = {"phone": {"min_length": 7}, "message": {"min_length": 10}}


def _cors(request, response):
    origin = request.headers.get("Origin", "")
    if origin in settings.SITE_ORIGINS:
        response["Access-Control-Allow-Origin"] = origin
        response["Vary"] = "Origin"
        response["Access-Control-Allow-Methods"] = "POST, OPTIONS"
        response["Access-Control-Allow-Headers"] = "Content-Type"
        response["Access-Control-Max-Age"] = "86400"
    return response


def email_inquiry(inq):
    """Straight to the company's Microsoft 365 mailbox through its MX host (no password: works once the
    server's address is in the domain's SPF record). Host not configured → only saved and pushed."""
    if not settings.INQUIRY_SMTP_HOST:
        return False
    body = (
        f"الشركة: {inq.company}\nالاسم: {inq.name}\nالهاتف: {inq.phone}\nالبريد: {inq.email}\n"
        f"المنتج: {inq.product or '-'}\nالكمية: {inq.quantity or '-'}\n\n{inq.message}\n\n"
        f"— من نموذج التواصل في alasfoodstuff.com ({inq.created_at:%Y-%m-%d %H:%M})"
    )
    try:
        conn = get_connection(
            "django.core.mail.backends.smtp.EmailBackend", host=settings.INQUIRY_SMTP_HOST, port=settings.INQUIRY_SMTP_PORT,
            username="", password="", use_tls=True, timeout=20,
        )
        subject = f"استفسار من الموقع — {inq.company}" + (f" — {inq.product}" if inq.product else "")
        EmailMessage(subject, body, settings.INQUIRY_FROM_EMAIL, [settings.INQUIRY_EMAIL], reply_to=[inq.email], connection=conn).send()
        return True
    except Exception:
        log.exception("Could not email site inquiry %s", inq.id)
        return False


class InquiryView(APIView):
    permission_classes = [permissions.AllowAny]
    authentication_classes = []
    throttle_scope = "inquiry"

    def options(self, request, *args, **kwargs):
        return _cors(request, Response(status=status.HTTP_204_NO_CONTENT))

    def post(self, request):
        s = InquirySerializer(data=request.data)
        if not s.is_valid():
            return _cors(request, Response({"detail": "invalid", "errors": s.errors}, status=status.HTTP_400_BAD_REQUEST))
        data = dict(s.validated_data)
        if data.pop("website", ""):
            return _cors(request, Response({"ok": True}, status=status.HTTP_201_CREATED))  # a bot: pretend it worked
        ip = (request.headers.get("X-Real-IP") or request.META.get("REMOTE_ADDR") or "").split(",")[0].strip() or None
        inq = SiteInquiry.objects.create(**data, ip=ip)
        if email_inquiry(inq):
            inq.emailed = True
            inq.save(update_fields=["emailed"])
        try:
            from apps.notifications.events import _notify_admins

            line = f"{inq.company} — {inq.name} — {inq.phone}" + (f" — {inq.product}" if inq.product else "")
            _notify_admins("استفسار جديد من الموقع 🌐", "New website inquiry 🌐", line, line, {"inquiry_id": inq.id})
        except Exception:
            log.exception("Could not push site inquiry %s", inq.id)
        return _cors(request, Response({"ok": True}, status=status.HTTP_201_CREATED))
