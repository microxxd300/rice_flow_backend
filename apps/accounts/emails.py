"""Branded RiceFlow emails (logo, colours, plain-text copy), sent in the background."""
import logging
from threading import Thread

from django.conf import settings
from django.core.mail import send_mail
from django.template.loader import render_to_string

logger = logging.getLogger('riceflow.email')


def _send(subject, text, html, to):
    try:
        send_mail(subject, text, settings.DEFAULT_FROM_EMAIL, [to], html_message=html)
    except Exception:  # noqa: BLE001 - a mail failure must never reach the user as a crash
        logger.exception('email could not be sent: %s', subject)


def send_branded(to, subject, text, template, context):
    """Render now (in the request) and send in a thread, so a slow mail server never
    holds up the response."""
    html = render_to_string(template, context)
    Thread(target=_send, args=(subject, text, html, to), daemon=True).start()
