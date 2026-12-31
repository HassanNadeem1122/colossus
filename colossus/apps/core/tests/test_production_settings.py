import os
import subprocess
import sys

from django.conf import settings
from django.test import SimpleTestCase


class ProductionSettingsTests(SimpleTestCase):
    def read(self, name, **environment):
        code = 'from colossus import production_settings; print(production_settings.%s)' % name
        return subprocess.run(
            [sys.executable, '-c', code],
            cwd=settings.BASE_DIR,
            env={**os.environ, 'SECRET_KEY': 'only-for-this-test', **environment},
            stdout=subprocess.PIPE, text=True, check=True
        ).stdout.strip()

    def test_links_in_emails_are_https(self):
        """
        The site sends every http request on to https. A mail program that
        presses the unsubscribe button doesn't follow.
        """
        self.assertEqual(self.read('COLOSSUS_HTTPS_ONLY'), 'True')
        self.assertEqual(self.read('COLOSSUS_HTTPS_ONLY', COLOSSUS_HTTPS_ONLY='False'), 'False')
