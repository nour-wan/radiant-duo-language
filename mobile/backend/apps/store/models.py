from django.core.validators import MinValueValidator
from decimal import Decimal

from django.db import models

from .delivery import DeliveryArea, DeliveryZone  # noqa: F401  (registers the models)


class StoreSettings(models.Model):
    """Single row of store-wide settings, editable from the admin app."""

    name_ar = models.CharField(max_length=120, default="آلاس لتجارة المواد الغذائية")
    name_en = models.CharField(max_length=120, default="Alas for Foodstuff Trading")
    about_ar = models.TextField(blank=True)
    about_en = models.TextField(blank=True)
    phone = models.CharField(max_length=32, default="0113333275", blank=True)
    mobile = models.CharField(max_length=32, default="0980387705", blank=True)
    whatsapp = models.CharField(max_length=32, default="+963980387705", blank=True)
    email = models.EmailField(default="info@alasfoodstuff.com", blank=True)
    website = models.URLField(default="https://alasfoodstuff.com", blank=True)
    address_ar = models.CharField(max_length=300, blank=True)
    address_en = models.CharField(max_length=300, blank=True)
    working_hours_ar = models.CharField(max_length=200, blank=True)
    working_hours_en = models.CharField(max_length=200, blank=True)
    facebook = models.URLField(blank=True)
    instagram = models.URLField(blank=True)
    telegram = models.URLField(blank=True)
    orders_enabled = models.BooleanField(default=True)
    min_order_total = models.DecimalField(max_digits=10, decimal_places=2, default=Decimal("0"))
    low_stock_threshold = models.PositiveIntegerField(default=10)
    # Discount given only to orders placed through the app (not phone orders)
    app_discount_enabled = models.BooleanField(default=True)
    app_discount_percent = models.DecimalField(max_digits=5, decimal_places=2, default=Decimal("2"))
    # Delivery: customer pickup and/or delivery with a fixed fee per zone
    pickup_enabled = models.BooleanField(default=True)
    pickup_address_ar = models.CharField(max_length=300, default="دمشق - الشعلان", blank=True)
    pickup_address_en = models.CharField(max_length=300, default="Damascus - Al-Shaalan", blank=True)
    delivery_enabled = models.BooleanField(default=True)
    delivery_currency_ar = models.CharField(max_length=20, default="ل.س")
    delivery_currency_en = models.CharField(max_length=20, default="SYP")
    # Max unpaid amount (SYP) per customer; empty = no limit
    default_credit_limit = models.DecimalField(max_digits=12, decimal_places=2, null=True, blank=True, validators=[MinValueValidator(Decimal("0"))])
    # Product prices are entered in USD; customers see SYP = USD × rate (see fx.py)
    usd_rate_mode = models.CharField(max_length=10, choices=[("auto", "Automatic (sp-today.com)"), ("manual", "Manual")], default="auto")
    usd_rate_side = models.CharField(max_length=4, choices=[("sell", "Sell"), ("buy", "Buy")], default="sell")
    usd_rate_manual = models.DecimalField(max_digits=10, decimal_places=2, null=True, blank=True, validators=[MinValueValidator(Decimal("1"))])
    syp_rounding = models.PositiveIntegerField(default=10, validators=[MinValueValidator(1)])
    usd_rate_error = models.CharField(max_length=200, blank=True)
    usd_rate_alerted_at = models.DateTimeField(null=True, blank=True)
    # Set once, when existing USD orders, balances and limits were converted to SYP
    syp_converted_rate = models.DecimalField(max_digits=10, decimal_places=2, null=True, blank=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name_plural = "store settings"

    def save(self, *args, **kwargs):
        self.pk = 1
        super().save(*args, **kwargs)

    @classmethod
    def load(cls):
        obj, _ = cls.objects.get_or_create(pk=1)
        return obj


class ExchangeRate(models.Model):
    """One reading of the USD rate in Damascus (new Syrian pounds). A reading that moved too much
    from the previous one is kept with accepted=False until the owner confirms it."""

    buy = models.DecimalField(max_digits=10, decimal_places=2)
    sell = models.DecimalField(max_digits=10, decimal_places=2)
    source_updated_at = models.CharField(max_length=40, blank=True)
    accepted = models.BooleanField(default=True)
    fetched_at = models.DateTimeField(auto_now_add=True, db_index=True)

    class Meta:
        ordering = ["-fetched_at", "-id"]


class LegalPage(models.Model):
    SLUGS = [
        ("privacy", "Privacy policy"),
        ("terms", "Terms & conditions"),
        ("returns", "Return & refund policy"),
        ("account-deletion", "Account deletion"),
    ]
    slug = models.SlugField(max_length=40, unique=True, choices=SLUGS)
    title_ar = models.CharField(max_length=150)
    title_en = models.CharField(max_length=150)
    body_ar = models.TextField()
    body_en = models.TextField()
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["id"]


class SiteInquiry(models.Model):
    """A message sent from the contact / quote form on alasfoodstuff.com. Kept here so none is lost,
    and also emailed to the company mailbox and pushed to the admin app."""

    company = models.CharField(max_length=150)
    name = models.CharField(max_length=120)
    phone = models.CharField(max_length=40)
    email = models.EmailField()
    product = models.CharField(max_length=200, blank=True)
    quantity = models.CharField(max_length=120, blank=True)
    message = models.TextField(max_length=4000)
    locale = models.CharField(max_length=5, blank=True)
    ip = models.GenericIPAddressField(null=True, blank=True)
    emailed = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)

    class Meta:
        ordering = ["-created_at", "-id"]
        verbose_name_plural = "site inquiries"

    def __str__(self):
        return f"{self.company} — {self.name}"
