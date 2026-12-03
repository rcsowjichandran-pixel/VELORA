import secrets
import smtplib
from datetime import timedelta

from django.conf import settings
from django.contrib.auth.hashers import check_password, make_password
from django.contrib.auth.models import User
from django.core.exceptions import ImproperlyConfigured
from django.core.mail import send_mail
from django.core.mail.message import BadHeaderError
from django.db import transaction
from django.utils import timezone

from .models import EmailLog, EmailOTP

OTP_LIFETIME = timedelta(minutes=10)
OTP_RESEND_COOLDOWN = timedelta(seconds=60)
OTP_SEND_WINDOW = timedelta(hours=1)
OTP_MAX_SENDS_PER_WINDOW = 5
OTP_MAX_ATTEMPTS = 5


class OTPRateLimitError(Exception):
    pass


class EmailDeliveryError(Exception):
    pass


def issue_email_otp(email, purpose, username='', password_hash=''):
    now = timezone.now()
    code = f'{secrets.randbelow(1_000_000):06d}'
    subject = 'Verify your Velora account' if purpose == EmailOTP.Purpose.REGISTRATION else 'Reset your Velora password'
    body = (
        f'Your Velora verification code is {code}. It expires in 10 minutes. '
        'Do not share this code with anyone.'
    )

    if settings.REQUIRE_OTP_EMAIL_DELIVERY and settings.EMAIL_BACKEND in (
        'django.core.mail.backends.console.EmailBackend',
        'django.core.mail.backends.dummy.EmailBackend',
        'django.core.mail.backends.filebased.EmailBackend',
        'django.core.mail.backends.locmem.EmailBackend',
    ):
        EmailLog.objects.create(
            recipient=email,
            subject=subject,
            result='Failed: email backend does not deliver to inboxes',
        )
        raise EmailDeliveryError('Verification email delivery is not configured. Please contact support.')

    try:
        with transaction.atomic():
            otp = EmailOTP.objects.select_for_update().filter(email=email, purpose=purpose).first()
            if otp:
                if now < otp.sent_at + OTP_RESEND_COOLDOWN:
                    raise OTPRateLimitError('Please wait before requesting another code.')
                if now < otp.window_started_at + OTP_SEND_WINDOW:
                    if otp.send_count >= OTP_MAX_SENDS_PER_WINDOW:
                        raise OTPRateLimitError('Too many codes requested. Try again later.')
                    otp.send_count += 1
                else:
                    otp.window_started_at = now
                    otp.send_count = 1
                otp.username = username
                otp.password_hash = password_hash
                otp.code_hash = make_password(code)
                otp.expires_at = now + OTP_LIFETIME
                otp.sent_at = now
                otp.attempts = 0
                otp.save()
            else:
                EmailOTP.objects.create(
                    email=email,
                    purpose=purpose,
                    username=username,
                    password_hash=password_hash,
                    code_hash=make_password(code),
                    expires_at=now + OTP_LIFETIME,
                    sent_at=now,
                    window_started_at=now,
                )

            try:
                sent = send_mail(
                    subject,
                    body,
                    settings.DEFAULT_FROM_EMAIL,
                    [email],
                    fail_silently=False,
                )
            except (
                BadHeaderError,
                ImproperlyConfigured,
                OSError,
                smtplib.SMTPException,
            ) as error:
                raise EmailDeliveryError(
                    'We could not send the verification email. Please try again later.'
                ) from error
            if sent != 1:
                raise EmailDeliveryError(
                    'We could not send the verification email. Please try again later.'
                )
    except EmailDeliveryError as error:
        failure = (
            f'Failed: {type(error.__cause__).__name__}'
            if error.__cause__
            else 'Not sent by configured backend'
        )
        EmailLog.objects.create(recipient=email, subject=subject, result=failure)
        raise

    EmailLog.objects.create(
        recipient=email,
        subject=subject,
        result='Accepted by configured backend',
    )


def _valid_otp(email, purpose, code):
    otp = EmailOTP.objects.select_for_update().filter(email=email, purpose=purpose).first()
    if not otp or not otp.code_hash or otp.expires_at <= timezone.now() or otp.attempts >= OTP_MAX_ATTEMPTS:
        return None
    if not check_password(code, otp.code_hash):
        otp.attempts += 1
        otp.save(update_fields=('attempts',))
        return None
    return otp


def _mark_otp_used(otp):
    otp.code_hash = ''
    otp.password_hash = ''
    otp.username = ''
    otp.expires_at = timezone.now()
    otp.attempts = OTP_MAX_ATTEMPTS
    otp.save(update_fields=('code_hash', 'password_hash', 'username', 'expires_at', 'attempts'))


def verify_registration_otp(email, code):
    with transaction.atomic():
        otp = _valid_otp(email, EmailOTP.Purpose.REGISTRATION, code)
        if not otp:
            return None
        user = User(
            username=otp.username,
            email=otp.email,
            password=otp.password_hash,
        )
        user.save()
        _mark_otp_used(otp)
        return user


def reset_account_password(email, code, new_password):
    with transaction.atomic():
        otp = _valid_otp(email, EmailOTP.Purpose.PASSWORD_RESET, code)
        if not otp:
            return False
        user = User.objects.select_for_update().filter(email__iexact=email, is_active=True).first()
        if not user:
            return False
        user.set_password(new_password)
        user.save(update_fields=('password',))
        _mark_otp_used(otp)
        return True
