import json
import re
from datetime import timedelta
from io import StringIO
from types import SimpleNamespace
from unittest.mock import patch

from asgiref.sync import sync_to_async
from channels.testing import WebsocketCommunicator
from django.contrib import admin
from django.contrib.auth.models import User
from django.core import mail
from django.core.cache import cache
from django.core.management import call_command
from django.test import RequestFactory, override_settings
from django.test import TestCase, TransactionTestCase
from django.utils import timezone
from rest_framework.test import APIClient

from shop.chat import (
    OUT_OF_SCOPE_REPLY,
    ChatProviderError,
    create_chat_message,
    generate_assistant_reply,
)
from shop.admin import OrderAdmin
from shop.models import (
    ChatConversation,
    ChatMessage,
    EmailLog,
    EmailOTP,
    NewsletterSubscriber,
    Category,
    Order,
    OrderItem,
    Payment,
    Product,
    StatusHistory,
)
from velora.asgi import application


@override_settings(EMAIL_BACKEND='django.core.mail.backends.locmem.EmailBackend', SECURE_SSL_REDIRECT=False)
class NewsletterConfirmationTests(TestCase):
    def setUp(self):
        cache.clear()

    def subscribe(self, email):
        return self.client.post('/api/newsletter/', {'email': email}, content_type='application/json')

    def test_existing_signup_gets_one_confirmation(self):
        subscriber = NewsletterSubscriber.objects.create(email='reader@example.com')
        self.assertEqual(self.subscribe('Reader@example.com').status_code, 200)
        self.assertEqual(self.subscribe('reader@example.com').status_code, 200)
        self.assertEqual(len(mail.outbox), 1)
        self.assertEqual(mail.outbox[0].to, [subscriber.email])
        self.assertIn('subscription is confirmed', mail.outbox[0].body)
        subscriber.refresh_from_db()
        self.assertIsNotNone(subscriber.confirmation_sent_at)
        self.assertEqual(NewsletterSubscriber.objects.count(), 1)

    def test_failed_send_can_be_retried(self):
        with patch('shop.views.send_mail', return_value=0):
            self.assertEqual(self.subscribe('reader@example.com').status_code, 503)
        self.assertIsNone(NewsletterSubscriber.objects.get().confirmation_sent_at)
        self.assertEqual(self.subscribe('reader@example.com').status_code, 200)
        self.assertEqual(len(mail.outbox), 1)

    @override_settings(EMAIL_BACKEND='django.core.mail.backends.console.EmailBackend')
    def test_demo_mode_reports_signup_without_claiming_delivery(self):
        response = self.subscribe('reader@example.com')
        self.assertEqual(response.status_code, 200)
        self.assertIn('not configured', response.json()['message'])
        self.assertIsNone(NewsletterSubscriber.objects.get().confirmation_sent_at)


class ChatApiTests(TestCase):
    def test_guest_can_create_anonymous_conversation(self):
        response = self.client.post(
            '/api/chat/',
            {},
            content_type='application/json',
        )
        self.assertEqual(response.status_code, 201)
        conversation = ChatConversation.objects.get(pk=response.json()['id'])
        self.assertEqual(conversation.name, 'Guest')
        self.assertEqual(conversation.email, '')

    @patch('shop.api.generate_assistant_reply', return_value='Use a gentle cleanser.')
    def test_guest_can_create_conversation_and_send_messages(self, generate_reply):
        response = self.client.post(
            '/api/chat/',
            {'name': 'Customer', 'email': 'customer@example.com'},
            content_type='application/json',
        )
        self.assertEqual(response.status_code, 201)
        conversation_id = response.json()['id']

        response = self.client.post(
            f'/api/chat/{conversation_id}/messages/',
            {'content': 'Hello, I need help.'},
            content_type='application/json',
        )
        self.assertEqual(response.status_code, 201)
        messages = response.json()['messages']
        self.assertEqual(messages[0]['sender'], ChatMessage.Sender.CUSTOMER)
        self.assertEqual(messages[1]['sender'], ChatMessage.Sender.ASSISTANT)
        generate_reply.assert_called_once()

        response = self.client.get(f'/api/chat/{conversation_id}/messages/')
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()[0]['content'], 'Hello, I need help.')

    @override_settings(GEMINI_API_KEY='')
    def test_python_question_gets_beauty_boundary_reply_without_provider(self):
        conversation = ChatConversation.objects.create(
            name='Customer',
            email='customer@example.com',
        )
        response = self.client.post(
            f'/api/chat/{conversation.pk}/messages/',
            {'content': 'What is Python?'},
            content_type='application/json',
        )
        self.assertEqual(response.status_code, 201)
        messages = response.json()['messages']
        self.assertEqual(messages[1]['sender'], ChatMessage.Sender.ASSISTANT)
        self.assertEqual(messages[1]['content'], OUT_OF_SCOPE_REPLY)

    @override_settings(GEMINI_API_KEY='')
    def test_greeting_gets_assistant_welcome_without_provider(self):
        conversation = ChatConversation.objects.create(
            name='Customer',
            email='customer@example.com',
        )
        response = self.client.post(
            f'/api/chat/{conversation.pk}/messages/',
            {'content': 'Hello!'},
            content_type='application/json',
        )
        self.assertEqual(response.status_code, 201)
        messages = response.json()['messages']
        self.assertEqual(messages[1]['sender'], ChatMessage.Sender.ASSISTANT)
        self.assertIn('Velora Beauty', messages[1]['content'])

    @override_settings(GEMINI_API_KEY='')
    def test_dry_skin_product_question_uses_catalog_without_provider(self):
        category = Category.objects.create(name='Moisturizers')
        Product.objects.create(
            category=category,
            name='Daily Cream',
            description='Fictional moisturiser from the demo catalog.',
            price='799.00',
            stock=5,
        )
        conversation = ChatConversation.objects.create(name='Guest', email='')
        response = self.client.post(
            f'/api/chat/{conversation.pk}/messages/',
            {'content':'For dry skin suggest me a product from your list.'},
            content_type='application/json',
        )
        self.assertEqual(response.status_code, 201)
        answer = response.json()['messages'][1]['content']
        self.assertIn('Daily Cream', answer)
        self.assertIn('₹799.00', answer)

    @override_settings(GEMINI_API_KEY='')
    def test_dry_skin_tips_get_safe_local_reply_without_provider(self):
        conversation = ChatConversation.objects.create(name='Guest', email='')
        response = self.client.post(
            f'/api/chat/{conversation.pk}/messages/',
            {'content': 'dry skin tips'},
            content_type='application/json',
        )
        self.assertEqual(response.status_code, 201)
        answer = response.json()['messages'][1]['content']
        self.assertIn('moisturizer', answer)
        self.assertIn('healthcare professional', answer)

    @override_settings(GEMINI_API_KEY='')
    def test_product_day_and_night_question_gets_safe_local_reply(self):
        conversation = ChatConversation.objects.create(name='Guest', email='')
        response = self.client.post(
            f'/api/chat/{conversation.pk}/messages/',
            {'content': 'can i use it day and night'},
            content_type='application/json',
        )
        self.assertEqual(response.status_code, 201)
        answer = response.json()['messages'][1]['content']
        self.assertIn('depends on the specific product', answer)
        self.assertIn('product name', answer)

    @patch('shop.chat.genai.Client')
    def test_out_of_scope_question_gets_fixed_refusal(self, client):
        client.return_value.models.generate_content.return_value.text = (
            '{"in_scope": false}'
        )
        conversation = ChatConversation.objects.create(
            name='Customer',
            email='customer@example.com',
        )
        message = ChatMessage.objects.create(
            conversation=conversation,
            content='Can you help me with something unrelated?',
        )
        with self.settings(GEMINI_API_KEY='test-key'):
            answer = generate_assistant_reply(conversation, message)
        self.assertEqual(answer, OUT_OF_SCOPE_REPLY)

    @patch('shop.chat.genai.Client')
    def test_beauty_question_gets_assistant_response(self, client):
        client.return_value.models.generate_content.side_effect = [
            SimpleNamespace(text='{"in_scope": true}'),
            SimpleNamespace(text='Choose a gentle cleanser for your skin type.'),
        ]
        conversation = ChatConversation.objects.create(
            name='Customer',
            email='customer@example.com',
        )
        message = ChatMessage.objects.create(
            conversation=conversation,
            content='How do I choose a gentle cleanser?',
        )
        with override_settings(GEMINI_API_KEY='test-key'):
            answer = generate_assistant_reply(conversation, message)
        self.assertIn('gentle cleanser', answer)
        self.assertEqual(client.return_value.models.generate_content.call_count, 2)

    @override_settings(GEMINI_API_KEY='')
    def test_missing_provider_key_is_reported(self):
        conversation = ChatConversation.objects.create(
            name='Customer',
            email='customer@example.com',
        )
        message = ChatMessage.objects.create(
            conversation=conversation,
            content='How do I apply moisturizer?',
        )
        with self.assertRaises(ChatProviderError):
            generate_assistant_reply(conversation, message)

    def test_empty_messages_are_rejected(self):
        conversation = ChatConversation.objects.create(
            name='Customer',
            email='customer@example.com',
        )
        response = self.client.post(
            f'/api/chat/{conversation.pk}/messages/',
            {'content': '   '},
            content_type='application/json',
        )
        self.assertEqual(response.status_code, 400)


class ChatWebsocketTests(TransactionTestCase):
    async def test_staff_reply_is_broadcast_to_conversation(self):
        conversation = await sync_to_async(ChatConversation.objects.create)(
            name='Customer',
            email='customer@example.com',
        )
        communicator = WebsocketCommunicator(
            application,
            f'/ws/chat/{conversation.pk}/',
            headers=[(b'origin', b'http://localhost:5173')],
        )
        connected, _ = await communicator.connect()
        self.assertTrue(connected)

        await sync_to_async(create_chat_message)(
            conversation,
            ChatMessage.Sender.STAFF,
            'How can we help?',
        )
        reply = await communicator.receive_json_from(timeout=1)
        self.assertEqual(reply['sender'], ChatMessage.Sender.STAFF)
        self.assertEqual(reply['content'], 'How can we help?')
        await communicator.disconnect()


@override_settings(
    EMAIL_BACKEND='django.core.mail.backends.locmem.EmailBackend',
    REQUIRE_OTP_EMAIL_DELIVERY=False,
    SECURE_SSL_REDIRECT=False,
)
class EmailVerificationTests(TestCase):
    registration_data = {
        'username': 'newbeautycustomer',
        'email': 'newcustomer@example.com',
        'password1': 'Strong-Customer-Password-42!',
        'password2': 'Strong-Customer-Password-42!',
    }

    def request_registration_code(self):
        response = self.client.post(
            '/api/register/',
            self.registration_data,
            content_type='application/json',
        )
        self.assertEqual(response.status_code, 202)
        self.assertFalse(User.objects.filter(username=self.registration_data['username']).exists())
        code = re.search(r'\b\d{6}\b', mail.outbox[-1].body)
        self.assertIsNotNone(code)
        return code.group()

    def test_registration_creates_account_only_after_email_code(self):
        code = self.request_registration_code()
        otp_log = EmailLog.objects.get(subject='Verify your Velora account')
        self.assertEqual(otp_log.recipient, self.registration_data['email'])
        self.assertEqual(otp_log.result, 'Accepted by configured backend')

        response = self.client.post(
            '/api/register/verify/',
            {'email': self.registration_data['email'], 'code': code},
            content_type='application/json',
        )

        self.assertEqual(response.status_code, 201)
        user = User.objects.get(username=self.registration_data['username'])
        self.assertEqual(user.email, self.registration_data['email'])
        self.assertTrue(user.check_password(self.registration_data['password1']))
        self.assertEqual(len(mail.outbox), 2)
        self.assertEqual(
            mail.outbox[-1].subject,
            'Welcome to Velora: your account is confirmed',
        )
        self.assertIn('account is ready', mail.outbox[-1].body)
        login_response = self.client.post(
            '/api/login/',
            {
                'username': self.registration_data['username'],
                'password': self.registration_data['password1'],
            },
            content_type='application/json',
        )
        self.assertEqual(login_response.status_code, 200)

    def test_wrong_registration_code_does_not_create_account(self):
        actual_code = self.request_registration_code()
        wrong_code = ('0' if actual_code[0] != '0' else '1') + actual_code[1:]

        response = self.client.post(
            '/api/register/verify/',
            {'email': self.registration_data['email'], 'code': wrong_code},
            content_type='application/json',
        )

        self.assertEqual(response.status_code, 400)
        self.assertFalse(User.objects.filter(username=self.registration_data['username']).exists())
        self.assertEqual(EmailOTP.objects.get(email=self.registration_data['email']).attempts, 1)
        self.assertEqual(len(mail.outbox), 1)

    def test_password_reset_code_changes_existing_account_password(self):
        user = User.objects.create_user(
            username='existingcustomer',
            email='existing@example.com',
            password='Old-Password-Here-123!',
        )
        response = self.client.post(
            '/api/password-reset/request/',
            {'email': user.email},
            content_type='application/json',
        )
        self.assertEqual(response.status_code, 202)
        code = re.search(r'\b\d{6}\b', mail.outbox[-1].body).group()

        response = self.client.post(
            '/api/password-reset/verify/',
            {
                'email': user.email,
                'code': code,
                'new_password1': 'New-Password-Here-456!',
                'new_password2': 'New-Password-Here-456!',
            },
            content_type='application/json',
        )

        self.assertEqual(response.status_code, 200)
        user.refresh_from_db()
        self.assertTrue(user.check_password('New-Password-Here-456!'))
        login_response = self.client.post(
            '/api/login/',
            {'username': user.username, 'password': 'New-Password-Here-456!'},
            content_type='application/json',
        )
        self.assertEqual(login_response.status_code, 200)

    def test_password_reset_request_does_not_disclose_unknown_email(self):
        existing = User.objects.create_user(
            username='knowncustomer',
            email='known@example.com',
            password='Old-Password-Here-123!',
        )
        known_response = self.client.post(
            '/api/password-reset/request/',
            {'email': existing.email},
            content_type='application/json',
        )
        unknown_response = self.client.post(
            '/api/password-reset/request/',
            {'email': 'missing@example.com'},
            content_type='application/json',
        )

        self.assertEqual(known_response.status_code, unknown_response.status_code)
        self.assertEqual(known_response.json(), unknown_response.json())

    @override_settings(
        EMAIL_BACKEND='shop.brevo_email.BrevoEmailBackend',
        BREVO_API_KEY='test-key',
        DEFAULT_FROM_EMAIL='VELORA <sender@example.com>',
        REQUIRE_OTP_EMAIL_DELIVERY=True,
    )
    @patch('shop.brevo_email.urlopen')
    def test_registration_sends_code_through_brevo(self, urlopen):
        urlopen.return_value.__enter__.return_value.status = 201
        response = self.client.post('/api/register/', self.registration_data, content_type='application/json')

        self.assertEqual(response.status_code, 202)
        request = urlopen.call_args.args[0]
        payload = json.loads(request.data)
        self.assertEqual(request.full_url, 'https://api.brevo.com/v3/smtp/email')
        self.assertEqual(request.get_header('Api-key'), 'test-key')
        self.assertEqual(payload['sender'], {'name': 'VELORA', 'email': 'sender@example.com'})
        self.assertEqual(payload['to'], [{'email': self.registration_data['email']}])
        self.assertRegex(payload['textContent'], r'verification code is \d{6}')

    @override_settings(
        REQUIRE_OTP_EMAIL_DELIVERY=True,
        EMAIL_BACKEND='django.core.mail.backends.console.EmailBackend',
    )
    @patch('shop.auth_verification.send_mail')
    def test_deployed_registration_rejects_console_email_backend(self, send_mail_mock):
        response = self.client.post('/api/register/', self.registration_data, content_type='application/json')

        self.assertEqual(response.status_code, 503)
        self.assertFalse(EmailOTP.objects.exists())
        self.assertEqual(EmailLog.objects.get().result, 'Failed: email backend does not deliver to inboxes')
        send_mail_mock.assert_not_called()

    @patch('shop.auth_verification.send_mail', side_effect=OSError('mail unavailable'))
    def test_registration_mail_failure_is_reported_without_creating_otp(self, send_mail_mock):
        response = self.client.post(
            '/api/register/',
            self.registration_data,
            content_type='application/json',
        )

        self.assertEqual(response.status_code, 503)
        self.assertEqual(EmailOTP.objects.count(), 0)
        self.assertEqual(
            EmailLog.objects.get(subject='Verify your Velora account').result,
            'Failed: OSError',
        )
        send_mail_mock.assert_called_once()


class OrderTrackingTests(TestCase):
    def test_customer_can_track_their_order_but_not_another_customers(self):
        customer = User.objects.create_user(username='trackingcustomer')
        other_customer = User.objects.create_user(username='othercustomer')
        order = Order.objects.create(
            user=customer,
            address='123 Beauty Street',
            total='24.00',
            status='Shipped',
            paid=True,
        )
        for status in ('Order Placed', 'Processing', 'Shipped'):
            StatusHistory.objects.create(order=order, status=status)

        customer_client = APIClient()
        customer_client.force_authenticate(user=customer)
        response = customer_client.get(f'/api/orders/{order.pk}/')

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()['status'], 'Shipped')
        self.assertEqual(
            [entry['status'] for entry in response.json()['history']],
            ['Order Placed', 'Processing', 'Shipped'],
        )

        other_client = APIClient()
        other_client.force_authenticate(user=other_customer)
        other_response = other_client.get(f'/api/orders/{order.pk}/')
        self.assertEqual(other_response.status_code, 404)


@override_settings(SECURE_SSL_REDIRECT=False)
class AdminDashboardTests(TestCase):
    def test_order_admin_shows_tracking_controls_and_history(self):
        user = User.objects.create_superuser(username='trackingadmin')
        order = Order.objects.create(user=user, total='10.00', paid=True)
        Order.objects.create(user=user, total='20.00')
        StatusHistory.objects.create(order=order, status='Order Placed')
        self.client.force_login(user)

        listing = self.client.get('/admin/shop/order/')
        self.assertContains(listing, f'{order} · View tracking')
        self.assertContains(listing, 'Step 1 of 5')
        self.assertContains(listing, 'Awaiting payment')
        detail = self.client.get(f'/admin/shop/order/{order.pk}/change/')
        self.assertContains(detail, 'Tracking status')
        self.assertContains(detail, 'Tracking history')
        self.assertContains(detail, 'Order Placed')

    def test_dashboard_includes_product_inventory_metrics(self):
        admin_user = User.objects.create_superuser(
            username='storeadmin',
            email='storeadmin@example.com',
            password='Admin-Password-123!',
        )
        category = Category.objects.create(name='Dashboard skincare')
        Product.objects.create(
            category=category,
            name='Out of stock serum',
            description='Serum',
            price='12.00',
            stock=0,
        )
        Order.objects.create(user=admin_user, total='10.00', paid=True)
        Order.objects.create(user=admin_user, total='20.00', payment_method=Order.PaymentMethod.COD)
        Order.objects.create(user=admin_user, total='30.00')
        self.client.force_login(admin_user)

        response = self.client.get('/admin/')

        self.assertEqual(response.status_code, 200)
        metrics = {label: value for label, value, *_ in response.context['store_metrics']}
        self.assertEqual(metrics['Active products'], 1)
        self.assertEqual(metrics['Low stock (5 or fewer)'], 1)
        self.assertEqual(metrics['Out of stock'], 1)
        payments, inventory = response.context['store_doughnuts']
        self.assertEqual(payments['segments'], [
            ('Paid', 1), ('Cash on delivery', 1), ('Online payment unconfirmed', 1),
        ])
        self.assertEqual(payments['stops'], [33.333, 66.667])
        self.assertEqual(inventory['segments'], [
            ('Healthy stock', 0), ('Low stock · 1–5', 0), ('Out of stock', 1),
        ])
        self.assertContains(response, 'Order payment breakdown')
        self.assertContains(response, 'Inventory by stock level')
        self.assertEqual(len(response.context['order_trend']), 7)
        self.assertContains(response, 'admin-dashboard.js')

    def test_dashboard_hides_charts_from_staff_without_model_permissions(self):
        staff = User.objects.create_user(username='limited-dashboard-staff', is_staff=True)
        self.client.force_login(staff)

        response = self.client.get('/admin/')

        self.assertEqual(response.status_code, 200)
        self.assertNotContains(response, 'Orders by day')
        self.assertNotContains(response, 'Inventory by stock level')
        self.assertNotContains(response, 'Order payment breakdown')


@override_settings(EMAIL_BACKEND='django.core.mail.backends.locmem.EmailBackend')
class EmailNotificationTests(TestCase):
    def setUp(self):
        mail.outbox.clear()
        self.user = User.objects.create_user(
            username='emailcustomer',
            email='emailcustomer@example.com',
            password='Customer-Password-123!',
        )
        self.order = Order.objects.create(
            user=self.user,
            address='123 Beauty Street',
            total='24.00',
        )

    @override_settings(DEBUG=True, RAZORPAY_KEY_ID='rzp_test_demo')
    def test_demo_order_advances_at_most_one_stage_per_hour_and_emails(self):
        self.order.paid = True
        self.order.save(update_fields=['paid'])
        Payment.objects.create(order=self.order, gateway_order='demo-captured', state='Captured')
        initial_status = StatusHistory.objects.create(order=self.order, status=self.order.status)

        def run_command():
            with self.captureOnCommitCallbacks(execute=True):
                call_command('advance_demo_orders', order=self.order.pk, stdout=StringIO())

        run_command()
        self.assertEqual(len(mail.outbox), 0)
        latest = initial_status
        for index, (expected, _) in enumerate(Order.STATUSES[1:], start=1):
            StatusHistory.objects.filter(pk=latest.pk).update(created=timezone.now() - timedelta(hours=2))
            run_command()
            self.order.refresh_from_db()
            self.assertEqual(self.order.status, expected)
            latest = self.order.history.latest('pk')
            self.assertEqual(latest.status, expected)
            self.assertEqual(len(mail.outbox), index)
            run_command()
            self.assertEqual(self.order.history.count(), index + 1)
            self.assertEqual(len(mail.outbox), index)

    def test_admin_can_mark_cash_on_delivery_order_paid(self):
        cod_order = Order.objects.create(
            user=self.user,
            address='123 Beauty Street',
            total='24.00',
            payment_method=Order.PaymentMethod.COD,
        )
        order_admin = OrderAdmin(Order, admin.site)
        request = RequestFactory().post(f'/admin/shop/order/{cod_order.pk}/change/')

        self.assertIn('paid', order_admin.get_readonly_fields(request, self.order))
        self.assertNotIn('paid', order_admin.get_readonly_fields(request, cod_order))
        cod_order.paid = True
        order_admin.save_model(
            request,
            cod_order,
            SimpleNamespace(changed_data=['paid']),
            change=True,
        )
        cod_order.refresh_from_db()
        self.assertTrue(cod_order.paid)

    def test_payment_verification_sends_order_and_payment_confirmations_once(self):
        payment = Payment.objects.create(
            order=self.order,
            gateway_order='gateway-order-1',
        )
        gateway = SimpleNamespace(
            utility=SimpleNamespace(verify_payment_signature=lambda _: None),
            payment=SimpleNamespace(
                fetch=lambda _: {
                    'order_id': payment.gateway_order,
                    'amount': 2400,
                    'currency': 'INR',
                    'status': 'captured',
                },
            ),
        )
        api_client = APIClient()
        api_client.force_authenticate(user=self.user)

        with patch('shop.api.client', return_value=gateway):
            with self.captureOnCommitCallbacks(execute=True):
                response = api_client.post(
                    f'/api/payments/{payment.pk}/verify/',
                    {
                        'razorpay_payment_id': 'gateway-payment-1',
                        'razorpay_signature': 'verified-signature',
                    },
                    format='json',
                )

            self.assertEqual(response.status_code, 200)
            self.assertEqual(len(mail.outbox), 2)
            self.assertIn('Order confirmation', mail.outbox[0].subject)
            self.assertIn('Payment confirmation', mail.outbox[1].subject)
            self.assertIn('INR 24.00', mail.outbox[1].body)
            self.assertIn('gateway-payment-1', mail.outbox[1].body)

            duplicate_response = api_client.post(
                f'/api/payments/{payment.pk}/verify/',
                {
                    'razorpay_payment_id': 'gateway-payment-1',
                    'razorpay_signature': 'verified-signature',
                },
                format='json',
            )
        self.assertEqual(duplicate_response.status_code, 200)
        self.assertEqual(len(mail.outbox), 2)

    def test_admin_status_changes_send_dispatch_and_delivery_emails(self):
        order_admin = OrderAdmin(Order, admin.site)
        request = RequestFactory().post(f'/admin/shop/order/{self.order.pk}/change/')

        expected_subjects = (
            ('Processing', 'Order status update'),
            ('Shipped', 'Your order has been dispatched'),
            ('Out for Delivery', 'Your order is out for delivery'),
            ('Delivered', 'Your order has been delivered'),
        )
        for status, expected_subject in expected_subjects:
            self.order.status = status
            with self.captureOnCommitCallbacks(execute=True):
                order_admin.save_model(
                    request,
                    self.order,
                    SimpleNamespace(changed_data=['status']),
                    change=True,
                )
            self.assertEqual(mail.outbox[-1].subject, f'{expected_subject} - {self.order}')

        with self.captureOnCommitCallbacks(execute=True):
            order_admin.save_model(
                request,
                self.order,
                SimpleNamespace(changed_data=[]),
                change=True,
            )
        self.assertEqual(len(mail.outbox), len(expected_subjects))
        self.assertEqual(
            list(self.order.history.order_by('created', 'pk').values_list('status', flat=True)),
            [status for status, _ in expected_subjects],
        )

    @patch('shop.views.send_mail', side_effect=OSError('mail unavailable'))
    def test_delivery_failure_is_logged_without_failing_the_order(self, send_mail_mock):
        from shop.views import notify_order_confirmation

        with self.assertLogs('shop.views', level='ERROR'):
            sent = notify_order_confirmation(self.order)

        self.assertFalse(sent)
        self.assertEqual(
            EmailLog.objects.get(subject=f'Order confirmation - {self.order}').result,
            'Failed: OSError',
        )
        send_mail_mock.assert_called_once()


@override_settings(RAZORPAY_KEY_ID='rzp_test_public', RAZORPAY_KEY_SECRET='test_secret')
class PaymentIntegrationTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(
            username='paymentcustomer',
            email='paymentcustomer@example.com',
            password='Customer-Password-123!',
        )
        self.order = Order.objects.create(
            user=self.user,
            address='123 Beauty Street',
            total='24.00',
        )
        self.payment = Payment.objects.create(
            order=self.order,
            gateway_order='gateway-order-1',
        )
        self.api_client = APIClient()
        self.api_client.force_authenticate(user=self.user)

    @override_settings(SECURE_SSL_REDIRECT=False, EMAIL_BACKEND='django.core.mail.backends.locmem.EmailBackend')
    def test_customer_can_select_pay_and_track_an_order(self):
        category = Category.objects.create(name='Journey skincare')
        product = Product.objects.create(category=category, name='Journey Serum', price='10.00', stock=5)
        customer = APIClient()
        catalog = customer.get('/api/products/', {'category': category.pk, 'q': 'Journey'})
        self.assertEqual(catalog.status_code, 200)
        self.assertEqual([item['id'] for item in catalog.json()], [product.pk])
        self.assertEqual(customer.get(f'/api/products/{product.pk}/').status_code, 200)

        login = customer.post('/api/login/', {
            'username': self.user.username, 'password': 'Customer-Password-123!',
        }, format='json')
        self.assertEqual(login.status_code, 200)
        customer.credentials(HTTP_AUTHORIZATION=f"Bearer {login.json()['access']}")

        gateway_id = 'gateway-order-journey'
        gateway = SimpleNamespace(
            order=SimpleNamespace(create=lambda _: {'id': gateway_id}),
            utility=SimpleNamespace(verify_payment_signature=lambda _: None),
            payment=SimpleNamespace(fetch=lambda _: {
                'order_id': gateway_id, 'amount': 2000, 'currency': 'INR', 'status': 'captured',
            }),
        )
        with patch('shop.api.client', return_value=gateway):
            checkout = customer.post('/api/checkout/', {
                'address': '123 Long Beauty Avenue',
                'items': {str(product.pk): 2},
            }, format='json')
            self.assertEqual(checkout.status_code, 200)
            payment = checkout.json()
            with self.captureOnCommitCallbacks(execute=True):
                verified = customer.post(f"/api/payments/{payment['id']}/verify/", {
                    'razorpay_payment_id': 'gateway-payment-journey',
                    'razorpay_signature': 'simulated-signature',
                }, format='json')
        self.assertEqual(verified.status_code, 200)

        tracked = customer.get(f"/api/orders/{payment['order']}/")
        self.assertEqual(tracked.status_code, 200)
        self.assertTrue(tracked.json()['paid'])
        self.assertEqual(tracked.json()['status'], 'Order Placed')
        self.assertEqual(Payment.objects.get(pk=payment['id']).state, 'Captured')
        product.refresh_from_db()
        self.assertEqual(product.stock, 3)
        self.assertEqual(len(mail.outbox), 2)

    def test_checkout_uses_database_prices_not_client_amount(self):
        category = Category.objects.create(name='Skincare')
        product = Product.objects.create(
            category=category,
            name='Daily Serum',
            description='Hydrating serum',
            price='10.00',
            stock=5,
        )
        gateway_orders = []

        def create_gateway_order(payload):
            gateway_orders.append(payload)
            return {'id': 'gateway-order-checkout'}

        gateway = SimpleNamespace(order=SimpleNamespace(create=create_gateway_order))
        with patch('shop.api.client', return_value=gateway):
            response = self.api_client.post(
                '/api/checkout/',
                {
                    'address': '123 Long Beauty Avenue',
                    'items': {str(product.pk): 2},
                    'amount': 1,
                },
                format='json',
            )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()['amount'], 2000)
        self.assertNotIn('secret', response.json())
        self.assertEqual(gateway_orders[0]['amount'], 2000)
        self.assertEqual(gateway_orders[0]['currency'], 'INR')
        self.assertTrue(Order.objects.filter(user=self.user, paid=False, total='20.00').exists())
        self.assertEqual(Payment.objects.get(gateway_order='gateway-order-checkout').state, 'Pending')

    @override_settings(RAZORPAY_KEY_ID='', RAZORPAY_KEY_SECRET='')
    def test_cod_checkout_creates_unpaid_order_and_reserves_stock(self):
        category = Category.objects.create(name='Skincare')
        product = Product.objects.create(
            category=category,
            name='Daily Serum',
            description='Hydrating serum',
            price='10.00',
            stock=5,
        )

        with patch('shop.api.client') as gateway, patch('shop.api.notify_order_confirmation') as notify:
            with self.captureOnCommitCallbacks(execute=True):
                response = self.api_client.post(
                    '/api/checkout/',
                    {
                        'address': '123 Long Beauty Avenue',
                        'items': {str(product.pk): 2},
                        'payment_method': 'cod',
                    },
                    format='json',
                )

        self.assertEqual(response.status_code, 201)
        order = Order.objects.get(pk=response.json()['order'])
        self.assertEqual(order.payment_method, Order.PaymentMethod.COD)
        self.assertFalse(order.paid)
        self.assertEqual(order.total, 20)
        self.assertFalse(Payment.objects.filter(order=order).exists())
        self.assertEqual(list(order.history.values_list('status', flat=True)), ['Order Placed'])
        product.refresh_from_db()
        self.assertEqual(product.stock, 3)
        gateway.assert_not_called()
        notify.assert_called_once_with(order)

    def test_failed_razorpay_order_can_create_a_new_payment_attempt(self):
        self.payment.state = 'Failed'
        self.payment.save(update_fields=['state'])
        gateway = SimpleNamespace(
            order=SimpleNamespace(create=lambda payload: {'id': 'gateway-order-retry'}),
        )

        with patch('shop.api.client', return_value=gateway):
            response = self.api_client.post(
                f'/api/orders/{self.order.pk}/retry-payment/',
                {'payment_method': 'razorpay'},
                format='json',
            )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()['order'], self.order.pk)
        self.assertEqual(response.json()['order_id'], 'gateway-order-retry')
        self.assertEqual(
            list(self.order.payments.order_by('pk').values_list('state', flat=True)),
            ['Failed', 'Pending'],
        )

    def test_failed_razorpay_order_can_switch_to_cod_and_reserve_stock(self):
        self.payment.state = 'Failed'
        self.payment.save(update_fields=['state'])
        category = Category.objects.create(name='Skincare')
        product = Product.objects.create(
            category=category,
            name='Daily Serum',
            description='Hydrating serum',
            price='12.00',
            stock=3,
        )
        OrderItem.objects.create(order=self.order, product=product, quantity=2, price='12.00')

        with patch('shop.api.client') as gateway, patch('shop.api.notify_order_confirmation') as notify:
            with self.captureOnCommitCallbacks(execute=True):
                response = self.api_client.post(
                    f'/api/orders/{self.order.pk}/retry-payment/',
                    {'payment_method': 'cod'},
                    format='json',
                )

        self.assertEqual(response.status_code, 200)
        self.order.refresh_from_db()
        product.refresh_from_db()
        self.assertEqual(self.order.payment_method, Order.PaymentMethod.COD)
        self.assertFalse(self.order.paid)
        self.assertEqual(product.stock, 1)
        self.assertEqual(list(self.order.history.values_list('status', flat=True)), ['Order Placed'])
        gateway.assert_not_called()
        notify.assert_called_once_with(self.order)

    def test_failed_payment_is_recorded_without_marking_order_paid(self):
        response = self.api_client.post(
            f'/api/payments/{self.payment.pk}/verify/',
            {'failed': True},
            format='json',
        )

        self.assertEqual(response.status_code, 200)
        self.payment.refresh_from_db()
        self.order.refresh_from_db()
        self.assertEqual(self.payment.state, 'Failed')
        self.assertFalse(self.order.paid)
        tracking = self.api_client.get(f'/api/orders/{self.order.pk}/')
        self.assertEqual(tracking.status_code, 200)
        self.assertEqual(tracking.json()['payment_state'], 'Failed')

    def test_payment_with_mismatched_gateway_amount_is_rejected(self):
        gateway = SimpleNamespace(
            utility=SimpleNamespace(verify_payment_signature=lambda _: None),
            payment=SimpleNamespace(
                fetch=lambda _: {
                    'order_id': self.payment.gateway_order,
                    'amount': 2399,
                    'currency': 'INR',
                    'status': 'captured',
                },
            ),
        )
        with patch('shop.api.client', return_value=gateway):
            response = self.api_client.post(
                f'/api/payments/{self.payment.pk}/verify/',
                {
                    'razorpay_payment_id': 'gateway-payment-1',
                    'razorpay_signature': 'verified-signature',
                },
                format='json',
            )

        self.assertEqual(response.status_code, 400)
        self.payment.refresh_from_db()
        self.order.refresh_from_db()
        self.assertEqual(self.payment.state, 'Pending')
        self.assertFalse(self.order.paid)
