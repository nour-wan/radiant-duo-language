from django.contrib import admin

from .models import LegalPage, SiteInquiry, StoreSettings

admin.site.register(StoreSettings)
admin.site.register(LegalPage)


@admin.register(SiteInquiry)
class SiteInquiryAdmin(admin.ModelAdmin):
    list_display = ["created_at", "company", "name", "phone", "email", "product", "emailed"]
    search_fields = ["company", "name", "phone", "email", "message"]
    readonly_fields = [f.name for f in SiteInquiry._meta.fields]
