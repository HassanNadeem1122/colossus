"""Colossus's own settings, with mail kept in memory and files in a scratch folder."""
import os

from colossus.settings import *  # noqa

_scratch = os.environ['HARNESS_MEDIA']
MEDIA_ROOT = os.path.join(_scratch, 'public')
PRIVATE_MEDIA_ROOT = os.path.join(_scratch, 'private')
EMAIL_BACKEND = 'django.core.mail.backends.locmem.EmailBackend'
MANAGERS = [('Manager', 'manager@example.com')]
SECRET_KEY = 'a key for tests only'
DEBUG = False
ALLOWED_HOSTS = ['testserver', 'mail.example.com']
MIDDLEWARE = [m for m in MIDDLEWARE if 'debug_toolbar' not in m]  # noqa
INSTALLED_APPS = [a for a in INSTALLED_APPS if a != 'debug_toolbar']  # noqa
CACHES = {'default': {'BACKEND': 'django.core.cache.backends.locmem.LocMemCache'}}
