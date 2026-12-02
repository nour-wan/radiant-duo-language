"""Contact / quote form of the website (alasfoodstuff.com) → saved, emailed to the company, pushed to the admin app."""

import logging
from html import escape

from django.conf import settings
from django.core.mail import EmailMultiAlternatives, get_connection
from django.utils import timezone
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


def _wa(phone):
    """wa.me link for a Syrian number written locally (09…) or internationally."""
    digits = "".join(ch for ch in phone if ch.isdigit())
    if digits.startswith("00"):
        digits = digits[2:]
    elif digits.startswith("0"):
        digits = "963" + digits[1:]
    return f"https://wa.me/{digits}"


def inquiry_email_parts(inq):
    """(subject, plain text, HTML) of the email the company receives for a website inquiry."""
    when = timezone.localtime(inq.created_at).strftime("%Y-%m-%d  %H:%M")
    rows = [
        ("الشركة", inq.company),
        ("الاسم", inq.name),
        ("الهاتف", inq.phone),
        ("البريد الإلكتروني", inq.email),
        ("المنتج المطلوب", inq.product or "—"),
        ("الكمية التقريبية", inq.quantity or "—"),
        ("لغة الزائر", "العربية" if inq.locale == "ar" else "English" if inq.locale == "en" else "—"),
        ("التاريخ", when),
    ]
    subject = f"استفسار من الموقع — {inq.company}" + (f" — {inq.product}" if inq.product else "")
    text = "\n".join(f"{k}: {v}" for k, v in rows) + f"\n\nالرسالة:\n{inq.message}\n\n— نموذج التواصل في alasfoodstuff.com"

    e = escape
    links = {
        "الهاتف": f'<a href="tel:{e(inq.phone)}" style="color:#225A39;text-decoration:none" dir="ltr">{e(inq.phone)}</a>'
                  f' &nbsp;·&nbsp; <a href="{e(_wa(inq.phone))}" style="color:#25A35A;text-decoration:none">واتساب</a>',
        "البريد الإلكتروني": f'<a href="mailto:{e(inq.email)}" style="color:#225A39;text-decoration:none" dir="ltr">{e(inq.email)}</a>',
        "التاريخ": f'<span dir="ltr">{e(when)}</span>',
    }
    trs = "".join(
        f'<tr><td style="padding:10px 14px;background:#F6F1E8;color:#6D5D52;font-size:14px;width:150px;border-bottom:1px solid #EADFCF;white-space:nowrap">{e(k)}</td>'
        f'<td style="padding:10px 14px;color:#2F1D12;font-size:15px;font-weight:bold;border-bottom:1px solid #EADFCF">{links.get(k) or e(str(v))}</td></tr>'
        for k, v in rows
    )
    message = e(inq.message).replace("\n", "<br>")
    html = f"""<!doctype html><html lang="ar" dir="rtl"><body style="margin:0;padding:0;background:#FBF6EE">
<table role="presentation" width="100%" cellpadding="0" cellspacing="0" style="background:#FBF6EE;padding:24px 0"><tr><td align="center">
<table role="presentation" width="600" cellpadding="0" cellspacing="0" style="max-width:600px;width:100%;background:#FFFFFF;border:1px solid #E5DACB;border-radius:12px;overflow:hidden;font-family:Tahoma,Arial,sans-serif;direction:rtl;text-align:right">
<tr><td style="background:#225A39;padding:20px 24px;color:#FFFFFF">
<div style="font-size:13px;color:#CFE3D3">آلاس لتجارة المواد الغذائية</div>
<div style="font-size:22px;font-weight:bold;margin-top:4px">استفسار جديد من الموقع</div></td></tr>
<tr><td style="padding:20px 24px 8px">
<table role="presentation" width="100%" cellpadding="0" cellspacing="0" style="border:1px solid #EADFCF;border-radius:8px;border-collapse:separate;overflow:hidden">{trs}</table></td></tr>
<tr><td style="padding:12px 24px 4px;color:#6D5D52;font-size:14px">الرسالة</td></tr>
<tr><td style="padding:0 24px 20px"><div style="background:#FFF9EC;border-right:4px solid #D9A441;border-radius:6px;padding:14px 16px;color:#2F1D12;font-size:15px;line-height:1.9">{message}</div></td></tr>
<tr><td style="padding:0 24px 22px;color:#6D5D52;font-size:13px">للرد على العميل اضغط «رد» مباشرة، فالرسالة تصل إلى بريده.</td></tr>
<tr><td style="background:#F6F1E8;padding:12px 24px;color:#8A7A6E;font-size:12px">أُرسلت تلقائياً من نموذج التواصل في <a href="https://alasfoodstuff.com" style="color:#225A39">alasfoodstuff.com</a></td></tr>
</table></td></tr></table></body></html>"""
    return subject, text, html


def email_inquiry(inq):
    """Straight to the company's Microsoft 365 mailbox through its MX host (no password: works once the
    server's address is in the domain's SPF record). Host not configured → only saved and pushed."""
    if not settings.INQUIRY_SMTP_HOST:
        return False
    subject, text, html = inquiry_email_parts(inq)
    try:
        conn = get_connection(
            "django.core.mail.backends.smtp.EmailBackend", host=settings.INQUIRY_SMTP_HOST, port=settings.INQUIRY_SMTP_PORT,
            username="", password="", use_tls=True, timeout=20,
        )
        msg = EmailMultiAlternatives(subject, text, settings.INQUIRY_FROM_EMAIL, [settings.INQUIRY_EMAIL], reply_to=[inq.email], connection=conn)
        msg.attach_alternative(html, "text/html")
        msg.send()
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
