import json
import logging
from email.utils import parseaddr
from urllib.error import HTTPError
from urllib.request import Request, urlopen

from django.conf import settings
from django.core.exceptions import ImproperlyConfigured
from django.core.mail.backends.base import BaseEmailBackend

logger = logging.getLogger(__name__)


def rejection_reason(error):
    try:
        details = json.loads(error.read(8192))
    except (ValueError, OSError):
        return 'no readable error details'
    if not isinstance(details, dict):
        return 'no readable error details'
    message = str(details.get('message', '')).lower()
    if 'ip address' in message:
        return 'check Brevo authorized IP settings'
    if 'key' in message and error.code == 401:
        return 'check BREVO_API_KEY on the running service'
    if 'sender' in message:
        return 'check the verified Brevo sender'
    return 'no recognized error details'


def brevo_address(value):
    name, address = parseaddr(value)
    return {'email': address, **({'name': name} if name else {})}


class BrevoEmailBackend(BaseEmailBackend):
    def send_messages(self, email_messages):
        sent = 0
        for message in email_messages or ():
            if not message.recipients():
                continue
            try:
                self.send_message(message)
            except (ImproperlyConfigured, OSError):
                if not self.fail_silently:
                    raise
            else:
                sent += 1
        return sent

    def send_message(self, message):
        if not settings.BREVO_API_KEY:
            raise ImproperlyConfigured('BREVO_API_KEY is required for Brevo email delivery.')

        # Velora's transactional messages use plain-text bodies.
        payload = {
            'sender': brevo_address(message.from_email),
            'to': [brevo_address(address) for address in message.to],
            'subject': message.subject,
            'textContent': message.body,
        }
        for field, addresses in (('cc', message.cc), ('bcc', message.bcc)):
            if addresses:
                payload[field] = [brevo_address(address) for address in addresses]
        if message.reply_to:
            payload['replyTo'] = brevo_address(message.reply_to[0])

        request = Request(
            'https://api.brevo.com/v3/smtp/email',
            data=json.dumps(payload).encode('utf-8'),
            headers={'api-key': settings.BREVO_API_KEY, 'Content-Type': 'application/json'},
            method='POST',
        )
        try:
            with urlopen(request, timeout=settings.EMAIL_TIMEOUT) as response:
                if response.status != 201:
                    raise OSError('Brevo did not accept the email.')
        except HTTPError as error:
            with error:
                logger.warning(
                    'Brevo rejected a transactional email (HTTP %s): %s',
                    error.code,
                    rejection_reason(error),
                )
            raise
