"""Shared by seed.py and replay.py. Runs on Python 3.6 with Django 2.1 and on 3.12 with 5.2.

Time, uuids and tokens come out the same on every run, so that two versions
of the app can be compared value by value.
"""
import os
import random
import sys
import uuid

import freezegun

os.environ['DJANGO_SETTINGS_MODULE'] = 'harness_settings'
sys.path[:0] = [os.path.dirname(os.path.abspath(__file__)), os.environ['APP_DIR']]


def fixed_ids(seed):
    ids, tokens = random.Random(seed), random.Random(seed + 1)
    real = uuid.uuid4

    def uuid4():
        # Celery asks for ids too, more often in some versions than in others.
        # Only the ones that models store come from the fixed list.
        if sys._getframe(1).f_globals['__name__'].startswith('django.db.models'):
            return uuid.UUID(int=ids.getrandbits(128), version=4)
        return real()
    uuid.uuid4 = uuid4
    letters = 'abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789'
    return lambda length=12, *args: ''.join(tokens.choice(letters) for _ in range(length))


def start(seed, when):
    freezer = freezegun.freeze_time(when)
    clock = freezer.start()
    token = fixed_ids(seed)
    import django
    django.setup()
    import colossus.apps.core.models
    colossus.apps.core.models.get_random_string = token
    return clock
