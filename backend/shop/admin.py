from datetime import timedelta

from django.contrib import admin
from django import forms
from django.conf import settings
from django.contrib.auth import get_user_model
from django.db.models import Count, Q, Sum
from django.db.models.functions import TruncDate
from django.utils import timezone
from django.utils.html import format_html

from .models import (
    Category, ChatConversation, ChatMessage, Contact, EditorialBlock, EmailLog, FooterLink,
    NewsletterSubscriber, Order, OrderItem, Payment, Product, Site, StatusHistory, StoreFAQ, StoreReview,
)
from .views import record_order_status
from .chat import create_chat_message


admin.site.site_header = 'Velora Beauty administration'
admin.site.site_title = 'Velora Beauty'
admin.site.index_title = 'Store overview'
admin.site.site_url = settings.STOREFRONT_URL
admin.site.index_template = 'admin/dashboard.html'
default_index = admin.site.index


def dashboard_doughnut(title, subtitle, segments):
    total = sum(count for _, count in segments)
    cumulative = 0
    stops = []
    for _, count in segments[:-1]:
        cumulative += count
        stops.append(round(cumulative * 100 / max(total, 1), 3))
    return {'title': title, 'subtitle': subtitle, 'total': total, 'segments': segments, 'stops': stops}


def dashboard(request, extra_context=None):
    user = request.user
    context = dict(extra_context or {})
    metrics = []
    doughnuts = []

    def can_view(model):
        opts = model._meta
        return user.has_perm(f'{opts.app_label}.view_{opts.model_name}') or user.has_perm(
            f'{opts.app_label}.change_{opts.model_name}'
        )

    if can_view(Order):
        orders = Order.objects.all()
        order_totals = orders.aggregate(
            count=Count('pk'),
            paid_count=Count('pk', filter=Q(paid=True)),
            cod=Count('pk', filter=Q(paid=False, payment_method=Order.PaymentMethod.COD)),
            sales=Sum('total', filter=Q(paid=True)),
        )
        doughnuts.append(dashboard_doughnut('Order payment breakdown', 'All orders', [
            ('Paid', order_totals['paid_count']),
            ('Cash on delivery', order_totals['cod']),
            ('Online payment unconfirmed', order_totals['count'] - order_totals['paid_count'] - order_totals['cod']),
        ]))
        metrics.extend([
            ('Paid sales', order_totals['sales'] or 0, 'admin:shop_order_changelist', '?paid__exact=1', '₹'),
            ('Orders', order_totals['count'], 'admin:shop_order_changelist', '', ''),
        ])
        context['recent_orders'] = orders.select_related('user').order_by('-created')[:5]
        today = timezone.localdate()
        days = [today - timedelta(days=offset) for offset in range(6, -1, -1)]
        counts = {
            row['day']: row['count']
            for row in orders.filter(created__date__range=(days[0], today))
            .annotate(day=TruncDate('created')).values('day').annotate(count=Count('pk')).order_by()
        }
        scale = max(counts.values(), default=1)
        context['order_trend'] = [
            (day, counts.get(day, 0), round(counts.get(day, 0) * 100 / scale))
            for day in days
        ]
    if can_view(Product):
        active_products = Product.objects.filter(active=True)
        stock = active_products.aggregate(
            active=Count('pk'),
            low=Count('pk', filter=Q(stock__lte=5)),
            out=Count('pk', filter=Q(stock=0)),
        )
        active_count, low_count, out_count = stock['active'], stock['low'], stock['out']
        metrics.extend([
            ('Active products', active_count, 'admin:shop_product_changelist', '?active__exact=1', ''),
            ('Low stock (5 or fewer)', low_count, 'admin:shop_product_changelist', '?stock_level=low&active__exact=1', ''),
            ('Out of stock', out_count, 'admin:shop_product_changelist', '?stock_level=out&active__exact=1', ''),
        ])
        doughnuts.append(dashboard_doughnut('Inventory by stock level', 'Active products', [
            ('Healthy stock', active_count - low_count),
            ('Low stock · 1–5', low_count - out_count),
            ('Out of stock', out_count),
        ]))
    if can_view(get_user_model()):
        metrics.append(('Customers', get_user_model().objects.filter(is_staff=False).count(), 'admin:auth_user_changelist', '?is_staff__exact=0', ''))
    if can_view(Contact):
        metrics.append(('Open messages', Contact.objects.filter(resolved=False).count(), 'admin:shop_contact_changelist', '?resolved__exact=0', ''))
    context['store_metrics'] = metrics
    context['store_doughnuts'] = doughnuts
    return default_index(request, context)


admin.site.index = dashboard


class ImagePreviewAdmin(admin.ModelAdmin):
    readonly_fields = ('image_preview',)

    @admin.display(description='Storefront image')
    def image_preview(self, obj):
        if obj and obj.image_url:
            return format_html(
                '<img src="{}" alt="" width="96" height="72" style="object-fit:contain;vertical-align:middle">',
                obj.image_url,
            )
        return 'No image'


class StockFilter(admin.SimpleListFilter):
    title = 'stock level'
    parameter_name = 'stock_level'

    def lookups(self, request, model_admin):
        return [('low', '5 or fewer'), ('out', 'Sold out')]

    def queryset(self, request, queryset):
        if self.value() == 'low':
            return queryset.filter(stock__lte=5)
        if self.value() == 'out':
            return queryset.filter(stock=0)
        return queryset


@admin.register(Product)
class ProductAdmin(ImagePreviewAdmin):
    readonly_fields = (*ImagePreviewAdmin.readonly_fields, 'alternate_preview')
    list_display = ('image_preview', 'name', 'category', 'price', 'stock', 'active', 'featured', 'carousel_order')
    list_display_links = ('name',)
    list_filter = ('category', 'active', 'featured', StockFilter)
    list_editable = ('stock', 'active', 'featured', 'carousel_order')
    search_fields = ('name', 'description', 'category__name')
    list_select_related = ('category',)
    ordering = ('name',)
    fieldsets = (
        ('Product details', {'fields': ('name', 'category', 'description', 'price', 'stock')}),
        ('Storefront visibility', {'fields': ('active', 'featured', 'carousel_order')}),
        ('Photography', {'fields': ('image_preview', 'image_upload', 'image'),
                         'description': 'An uploaded image takes priority over the external URL and bundled photo.'}),
        ('Discovery hover photo', {
            'fields': ('alternate_preview', 'alternate_upload', 'alternate_image'),
            'description': 'Shown on hover or keyboard focus in the homepage discovery cards. An upload takes priority over the URL and bundled photo.',
        }),
    )

    @admin.display(description='Current alternate photo')
    def alternate_preview(self, obj):
        if obj and obj.alternate_image_url:
            return format_html('<img src="{}" alt="" width="96" height="72" style="object-fit:contain">', obj.alternate_image_url)
        return 'No alternate photo'


@admin.register(Category)
class CategoryAdmin(ImagePreviewAdmin):
    list_display = ('name', 'image_preview', 'storefront_order')
    list_editable = ('storefront_order',)
    ordering = ('storefront_order', 'pk')
    search_fields = ('name',)
    fields = ('name', 'storefront_order', 'image_preview', 'image_upload', 'image')


@admin.register(Site)
class SiteAdmin(ImagePreviewAdmin):
    list_display = ('brand', 'headline', 'email')
    fieldsets = (
        ('Brand and contact', {'fields': ('brand', 'email', 'contact_phone', 'contact_address')}),
        ('Homepage', {'fields': ('hero_label', 'headline', 'subtitle', 'hero_button', 'hero_ticker', 'image_preview',
                                 'image_upload', 'banner', 'discovery_heading', 'discovery_intro', 'category_heading',
                                 'featured_heading', 'faq_heading', 'reviews_heading')}),
        ('Promotion and shop', {'fields': ('promotion', 'promotion_button', 'shop_heading')}),
        ('Store pages', {'fields': ('about', 'privacy', 'terms'),
                         'description': 'For policy pages, start a heading with ## and leave a blank line between paragraphs.'}),
    )

    def has_add_permission(self, request):
        return super().has_add_permission(request) and not Site.objects.exists()


@admin.register(FooterLink)
class FooterLinkAdmin(admin.ModelAdmin):
    list_display = ('label', 'group', 'destination', 'position', 'active')
    list_editable = ('position', 'active')
    list_filter = ('group', 'active')
    search_fields = ('label', 'destination')


@admin.register(EditorialBlock)
class EditorialAdmin(ImagePreviewAdmin):
    list_display = ('placement', 'heading', 'image_preview', 'active')
    list_editable = ('active',)
    fields = ('placement', 'heading', 'body', 'active', 'image_preview', 'image_upload', 'image')


@admin.register(StoreFAQ)
class FAQAdmin(admin.ModelAdmin):
    list_display = ('question', 'position', 'published')
    list_editable = ('position', 'published')
    search_fields = ('question', 'answer')


@admin.register(StoreReview)
class StoreReviewAdmin(admin.ModelAdmin):
    list_display = ('product', 'display_name', 'rating', 'published', 'is_demo', 'created')
    list_editable = ('published',)
    list_filter = ('published', 'is_demo', 'rating')
    search_fields = ('product__name', 'display_name', 'text')
    readonly_fields = ('created',)
    autocomplete_fields = ('product',)
    ordering = ('-created',)


@admin.register(NewsletterSubscriber)
class NewsletterSubscriberAdmin(admin.ModelAdmin):
    list_display = ('email', 'subscribed_at', 'confirmation_sent_at')
    search_fields = ('email',)
    readonly_fields = ('email', 'subscribed_at', 'confirmation_sent_at')
    ordering = ('-subscribed_at',)

    def has_add_permission(self, request):
        return False


class Items(admin.TabularInline):
    model = OrderItem
    extra = 0
    can_delete = False
    readonly_fields = ('product', 'quantity', 'price')

    def has_add_permission(self, request, obj=None):
        return False


class OrderTrackingHistory(admin.TabularInline):
    model = StatusHistory
    verbose_name_plural = 'Tracking history'
    fields = ('status', 'created')
    readonly_fields = fields
    ordering = ('-created', '-pk')
    extra = 0
    can_delete = False

    def has_add_permission(self, request, obj=None):
        return False

    def has_change_permission(self, request, obj=None):
        return False


@admin.register(Order)
class OrderAdmin(admin.ModelAdmin):
    list_display = ('tracking_order', 'tracking_progress', 'user', 'total', 'payment_method', 'paid', 'created')
    list_filter = ('payment_method', 'paid', 'status', 'created')
    list_select_related = ('user',)
    search_fields = ('=id', 'user__username', 'user__email')
    ordering = ('-created',)
    inlines = (OrderTrackingHistory, Items)
    readonly_fields = ('user', 'address', 'total', 'payment_method', 'paid', 'created')

    def has_add_permission(self, request):
        return False

    @admin.display(description='Order tracking', ordering='pk')
    def tracking_order(self, order):
        return f'{order} · View tracking'

    @admin.display(description='Tracking progress', ordering='status')
    def tracking_progress(self, order):
        if order.payment_method == Order.PaymentMethod.RAZORPAY and not order.paid:
            return 'Awaiting payment'
        stages = [label for _, label in Order.STATUSES]
        step = next(
            (index for index, (value, _) in enumerate(Order.STATUSES, start=1) if value == order.status),
            0,
        )
        if not step:
            return order.status
        return format_html(
            '<div class="admin-tracking-progress"><strong>{}</strong>'
            '<progress value="{}" max="{}" aria-label="Tracking progress for {}"></progress>'
            '<small>Step {} of {}</small></div>',
            stages[step - 1], step, len(stages), order, step, len(stages),
        )

    def formfield_for_choice_field(self, db_field, request, **kwargs):
        if db_field.name == 'status':
            kwargs.update(
                label='Tracking status',
                help_text='Save a new status to update customer tracking and send a notification email.',
            )
        return super().formfield_for_choice_field(db_field, request, **kwargs)

    def get_readonly_fields(self, request, obj=None):
        fields = super().get_readonly_fields(request, obj)
        if obj and obj.payment_method == Order.PaymentMethod.COD:
            return tuple(field for field in fields if field != 'paid')
        return fields

    def save_model(self, request, obj, form, change):
        super().save_model(request, obj, form, change)
        if change and 'status' in form.changed_data:
            record_order_status(obj)


@admin.register(Contact)
class ContactAdmin(admin.ModelAdmin):
    list_display = ('name', 'email', 'created', 'resolved')
    list_filter = ('resolved', 'created')
    search_fields = ('name', 'email', 'message')
    readonly_fields = ('name', 'email', 'message', 'created')
    ordering = ('-created',)

    def has_add_permission(self, request):
        return False


class ChatMessageInlineForm(forms.ModelForm):
    class Meta:
        model = ChatMessage
        fields = ('content',)

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        if self.instance.pk:
            self.fields['content'].disabled = True


class ChatMessageInline(admin.TabularInline):
    model = ChatMessage
    form = ChatMessageInlineForm
    extra = 1
    can_delete = False
    fields = ('sender_label', 'content', 'created')
    readonly_fields = ('sender_label', 'created')

    @admin.display(description='From')
    def sender_label(self, obj):
        return obj.get_sender_display() if obj.pk else 'Staff reply'


@admin.register(ChatConversation)
class ChatConversationAdmin(admin.ModelAdmin):
    list_display = ('name', 'email', 'is_open', 'created', 'updated')
    list_filter = ('is_open', 'created')
    search_fields = ('name', 'email', 'messages__content')
    readonly_fields = ('id', 'created', 'updated')
    fields = ('id', 'name', 'email', 'is_open', 'created', 'updated')
    inlines = (ChatMessageInline,)
    ordering = ('-updated',)

    def save_formset(self, request, form, formset, change):
        if formset.model is not ChatMessage:
            return super().save_formset(request, form, formset, change)
        instances = formset.save(commit=False)
        for instance in instances:
            if instance._state.adding and instance.content.strip():
                create_chat_message(form.instance, ChatMessage.Sender.STAFF, instance.content.strip())
        formset.save_m2m()


class ReadOnlyAdmin(admin.ModelAdmin):
    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(Payment)
class PaymentAdmin(ReadOnlyAdmin):
    list_display = ('order', 'amount', 'gateway_order', 'gateway_payment', 'state', 'created')
    list_filter = ('state', 'created')
    list_select_related = ('order',)
    search_fields = ('gateway_order', 'gateway_payment', '=order__id')
    ordering = ('-created',)

    @admin.display(description='Amount (INR)', ordering='order__total')
    def amount(self, obj):
        return obj.order.total


@admin.register(StatusHistory)
class StatusHistoryAdmin(ReadOnlyAdmin):
    list_display = ('order', 'status', 'created')
    list_filter = ('status', 'created')
    search_fields = ('=order__id',)
    ordering = ('-created',)


@admin.register(EmailLog)
class EmailLogAdmin(ReadOnlyAdmin):
    list_display = ('recipient', 'subject', 'result', 'created')
    search_fields = ('recipient', 'subject')
    ordering = ('-created',)
