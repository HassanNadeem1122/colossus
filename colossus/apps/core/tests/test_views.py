import re
import shutil
import tempfile
from pathlib import Path

from django.conf import settings
from django.contrib.staticfiles import finders
from django.contrib.staticfiles.management.commands import collectstatic
from django.core.management import call_command
from django.template.loader import render_to_string
from django.test import SimpleTestCase, override_settings
from django.urls import resolve, reverse

from colossus.apps.core import views
from colossus.test.testcases import AuthenticatedTestCase, TestCase


class CoreLoginRequiredTests(TestCase):
    """
    Test if all the urls from core's app are protected with login_required decorator
    Perform a GET request to all urls. The expected outcome is a redirection to the login page.
    """
    def test_redirection(self):
        patterns = [
            'dashboard',
            'settings',
        ]
        for url_name in patterns:
            with self.subTest(url_name=url_name):
                url = reverse(url_name)
                response = self.client.get(url)
                self.assertRedirectsLoginRequired(response, url)


class DashboardViewTests(AuthenticatedTestCase):
    def setUp(self):
        super().setUp()
        self.url = reverse('dashboard')
        self.response = self.client.get(self.url)

    def test_status_code_200(self):
        self.assertEqual(self.response.status_code, 200)

    def test_view_function(self):
        view = resolve('/')
        self.assertEqual(view.func, views.dashboard)

    def test_response_context(self):
        context = self.response.context
        self.assertEqual('dashboard', context['menu'])


class StaticFileTests(SimpleTestCase):
    """
    The Docker image and Heroku use a storage that stops when a file is missing.
    The error pages named a Bootstrap folder that was gone, so a wrong address
    ended in a crash instead of "Page Not Found".
    """

    def test_templates_only_name_files_that_exist(self):
        for template in Path(settings.BASE_DIR, 'colossus').rglob('*.html'):
            for name in re.findall(r"{% static ['\"]([^'\"]+)['\"]", template.read_text(encoding='utf-8')):
                with self.subTest(template=template.name, file=name):
                    self.assertIsNotNone(finders.find(name))

    def test_error_pages_with_the_docker_storage(self):
        folder = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, folder)
        storages = {
            'default': {'BACKEND': 'django.core.files.storage.FileSystemStorage'},
            'staticfiles': {'BACKEND': 'django.contrib.staticfiles.storage.ManifestStaticFilesStorage'},
        }
        with override_settings(STATIC_ROOT=folder, STORAGES=storages):
            call_command(collectstatic.Command(), interactive=False, verbosity=0)
            for code in ('403', '404', '500'):
                with self.subTest(code=code):
                    self.assertIn(code, render_to_string(f'{code}.html'))
