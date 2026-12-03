from datetime import timedelta
from time import sleep

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.db import close_old_connections, transaction
from django.utils import timezone

from shop.models import Order
from shop.views import record_order_status

STATUS_SEQUENCE = tuple(status for status, _ in Order.STATUSES)
NEXT_STATUS = dict(zip(STATUS_SEQUENCE, STATUS_SEQUENCE[1:]))


class Command(BaseCommand):
    help = 'Simulate hourly tracking updates and emails for local paid Razorpay test orders.'

    def add_arguments(self, parser):
        parser.add_argument('--order', type=int, help='Only advance this order ID.')
        parser.add_argument('--watch', action='store_true', help='Keep checking for due orders every minute.')

    def handle(self, *args, **options):
        if not settings.DEBUG or not settings.RAZORPAY_KEY_ID.startswith('rzp_test_'):
            raise CommandError('Tracking simulation requires local DEBUG=1 and a Razorpay test key.')

        order_id = options['order']
        if options['watch']:
            self.stdout.write('Checking for due demo tracking updates every minute.')
        while True:
            close_old_connections()
            advanced = self.advance_due_orders(order_id)
            if advanced or not options['watch']:
                self.stdout.write(f'Advanced {advanced} demo order(s).')
            if not options['watch']:
                return
            if order_id is not None and not Order.objects.filter(
                pk=order_id, paid=True, status__in=NEXT_STATUS
            ).exists():
                return
            try:
                sleep(60)
            except KeyboardInterrupt:
                return

    def advance_due_orders(self, order_id):
        cutoff = timezone.now() - timedelta(hours=1)
        eligible = Order.objects.filter(
            paid=True,
            payment_method=Order.PaymentMethod.RAZORPAY,
            payments__state='Captured',
            status__in=NEXT_STATUS,
        )
        if order_id is not None:
            eligible = eligible.filter(pk=order_id)

        advanced = 0
        for pk in list(eligible.values_list('pk', flat=True).distinct()):
            with transaction.atomic():
                order = Order.objects.select_for_update().get(pk=pk)
                previous_status = order.status
                next_status = NEXT_STATUS.get(previous_status)
                last_change = order.history.order_by('-created', '-pk').values_list('created', flat=True).first()
                if not order.paid or not next_status or (last_change or order.created) > cutoff:
                    continue
                if Order.objects.filter(pk=pk, paid=True, status=previous_status).update(status=next_status):
                    order.status = next_status
                    record_order_status(order)
                    advanced += 1
        return advanced
