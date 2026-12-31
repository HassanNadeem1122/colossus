import shutil
import tempfile

from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import override_settings
from django.urls import reverse

from colossus.apps.lists.models import SubscriberImport
from colossus.apps.lists.tests.factories import MailingListFactory
from colossus.apps.subscribers.models import Subscriber
from colossus.test.testcases import AuthenticatedTestCase


class CsvFileTests(AuthenticatedTestCase):
    """The same three people, saved by different programs."""

    def setUp(self):
        super().setUp()
        self.mailing_list = MailingListFactory()
        self.folder = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.folder)
        storage = SubscriberImport._meta.get_field('file').storage
        old = storage._location
        storage._location = self.folder
        storage.__dict__.pop('base_location', None)
        storage.__dict__.pop('location', None)

        def restore():
            storage._location = old
            storage.__dict__.pop('base_location', None)
            storage.__dict__.pop('location', None)
        self.addCleanup(restore)

    def upload(self, content):
        upload = self.client.post(
            reverse('lists:csv_import_subscribers', args=[self.mailing_list.pk]),
            {'file': SimpleUploadedFile('people.csv', content)}
        )
        preview = self.client.get(upload['Location'])
        self.assertEqual(preview.status_code, 200)
        return upload['Location']

    def people(self, content):
        with override_settings(CELERY_TASK_ALWAYS_EAGER=True):
            self.client.post(self.upload(content), {
                '__column_0': 'email', '__column_1': 'name', 'subscriber_status': 2, 'strategy': 3, 'submit': 'import'
            })
        return list(Subscriber.objects.order_by('email').values_list('email', 'name'))

    def test_programs(self):
        expected = [('ann@example.com', 'Ann'), ('bob@example.com', 'Smith, Bob'), ('zoe@example.com', 'Zoë')]
        text = 'email,name\r\nann@example.com,Ann\r\nbob@example.com,"Smith, Bob"\r\nzoe@example.com,Zoë\r\n'
        with_semicolons = text.replace('"Smith, Bob"', '*').replace(',', ';').replace('*', 'Smith, Bob')
        for name, content in (
            ('UTF-8', text.encode()),
            ('Excel, "CSV"', text.encode('cp1252')),
            ('Excel, "CSV UTF-8"', text.encode('utf-8-sig')),
            ('Excel with a decimal comma', with_semicolons.encode('cp1252')),
            ('tabs', with_semicolons.replace(';', '\t').encode()),
            ('old Mac line ends', text.replace('\r\n', '\r').encode()),
            ('empty lines', text.replace('\r\n', '\r\n\r\n').encode()),
        ):
            with self.subTest(program=name):
                Subscriber.objects.all().delete()
                self.assertEqual(self.people(content), expected)

    def test_headings_that_hide_the_separator(self):
        for content in (
            '\r\nemail;name\r\nann@example.com;Ann\r\n',
            'email;"Name, first"\r\nann@example.com;Ann\r\n',
            'email;Name, first\r\nann@example.com;Ann\r\n',
            'email,"Name; first"\r\nann@example.com,Ann\r\n',
            'email\tName, first\r\nann@example.com\tAnn\r\n',
        ):
            with self.subTest(content=content):
                Subscriber.objects.all().delete()
                self.assertEqual(self.people(content.encode()), [('ann@example.com', 'Ann')])

    def test_a_file_with_nothing_in_it(self):
        self.upload(b'\r\n')


class SmtpSettingsTests(AuthenticatedTestCase):
    def test_a_server_that_does_not_exist(self):
        url = reverse('lists:smtp', args=[MailingListFactory().pk])
        response = self.client.post(url, {'smtp_host': 'no-such-host.invalid', 'smtp_port': 25})
        self.assertContains(response, 'Could not connect')

    def test_both_kinds_of_encryption(self):
        url = reverse('lists:smtp', args=[MailingListFactory().pk])
        response = self.client.post(url, {
            'smtp_host': '127.0.0.1', 'smtp_port': 465, 'smtp_use_tls': 'on', 'smtp_use_ssl': 'on'
        })
        self.assertContains(response, 'Choose TLS or SSL, not both')

    def test_going_back_to_the_mail_server_of_the_site(self):
        mailing_list = MailingListFactory(smtp_host='mail.example.com', smtp_username='ann', smtp_password='secret')
        with override_settings(EMAIL_HOST='no-such-host.invalid'):
            response = self.client.post(reverse('lists:smtp', args=[mailing_list.pk]), {'smtp_host': ''})
        self.assertEqual(response.status_code, 302)
        mailing_list.refresh_from_db()
        self.assertEqual(mailing_list.smtp_host, '')

    def test_the_password_is_not_on_the_screen(self):
        mailing_list = MailingListFactory(smtp_password='secret')
        page = self.client.get(reverse('lists:smtp', args=[mailing_list.pk])).content.decode()
        self.assertRegex(page, r'<input type="password" name="smtp_password"')
