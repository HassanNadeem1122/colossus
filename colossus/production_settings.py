# flake8: noqa

import logging
import string

from django.core.exceptions import ImproperlyConfigured

import sentry_sdk
from sentry_sdk.integrations.logging import (
    LoggingIntegration, ignore_logger_for_events,
)

from .settings import *

if SECRET_KEY == string.ascii_letters:
    # Anyone can read the default on GitHub and log in as anyone with it.
    raise ImproperlyConfigured('Set SECRET_KEY to a long random text of your own.')

# ==============================================================================
# SECURITY SETTINGS
# ==============================================================================

CSRF_COOKIE_SECURE = True
CSRF_COOKIE_HTTPONLY = True
SECURE_HSTS_SECONDS = 60 * 60 * 24 * 7 * 52  # one year
SECURE_HSTS_INCLUDE_SUBDOMAINS = True
SECURE_SSL_REDIRECT = True
COLOSSUS_HTTPS_ONLY = config('COLOSSUS_HTTPS_ONLY', default=True, cast=bool)  # the links in emails
SECURE_CONTENT_TYPE_NOSNIFF = True
SECURE_PROXY_SSL_HEADER = ('HTTP_X_FORWARDED_PROTO', 'https')
SESSION_COOKIE_SECURE = True


# ==============================================================================
# LOGGING SETTINGS
# ==============================================================================

LOGGING = {
    'version': 1,
    'disable_existing_loggers': False,
    'formatters': {
        'console': {
            'format': '%(asctime)s %(name)-12s %(levelname)-8s %(message)s',
        },
    },
    'handlers': {
        'null': {
            'level': 'DEBUG',
            'class': 'logging.NullHandler',
        },
        'console': {
            'class': 'logging.StreamHandler',
            'formatter': 'console',
        },
    },
    'loggers': {
        '': {
            'handlers': ['console'],
            'level': 'WARNING',
        },
        'colossus': {
            'handlers': ['console'],
            'level': 'INFO',
            'propagate': False,
        },
        'django.security.DisallowedHost': {
            'handlers': ['null'],
            'propagate': False,
        },
    }
}


# ==============================================================================
# THIRD-PARTY APPS SETTINGS
# ==============================================================================

# Raven sent warnings as events of their own. sentry-sdk only sends errors
# unless it is told otherwise. It would also copy every log line from INFO up,
# with the name and address of whoever logs in, so that is off. It doesn't look
# at the handlers above. Without a DSN nothing is sent.
ignore_logger_for_events('django.security.DisallowedHost')
sentry_sdk.init(
    dsn=config('SENTRY_DSN', default=''),
    integrations=[LoggingIntegration(level=None, event_level=logging.WARNING)],
)
