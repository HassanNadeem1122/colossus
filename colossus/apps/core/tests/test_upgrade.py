"""
What broke on the way from Django 2.1 to 5.2 without any other test noticing.
"""
import datetime
import shutil
import tempfile
from unittest import skipIf

import django
from django.contrib.staticfiles.management.commands import collectstatic
from django.core.cache import cache
from django.core.management import call_command
from django.test import SimpleTestCase, override_settings
from django.urls import reverse

from colossus.apps.accounts.tests.factories import UserFactory
from colossus.apps.campaigns.constants import CampaignTypes
from colossus.apps.campaigns.models import Campaign
from colossus.apps.campaigns.tests.factories import (
    CampaignFactory, EmailFactory,
)
from colossus.apps.lists.tests.factories import MailingListFactory
from colossus.apps.subscribers.models import Subscriber
from colossus.apps.subscribers.tests.factories import SubscriberFactory
from colossus.apps.templates.tests.factories import EmailTemplateFactory
from colossus.test.testcases import AuthenticatedTestCase, TestCase


class PreviewFrameTests(AuthenticatedTestCase):
    """Django 3.0 started to forbid frames, and the previews are frames."""

    def test_campaign_preview(self):
        campaign = CampaignFactory(campaign_type=CampaignTypes.REGULAR)
        EmailFactory(campaign=campaign)
        url = reverse('campaigns:campaign_preview_email', args=[campaign.pk])
        response = self.client.get(url, HTTP_ACCEPT='text/html')
        self.assertEqual((response.status_code, response['X-Frame-Options']), (200, 'SAMEORIGIN'))

    def test_template_preview(self):
        template = EmailTemplateFactory()
        url = reverse('templates:emailtemplate_preview', args=[template.pk])
        response = self.client.get(url, HTTP_ACCEPT='text/html')
        self.assertEqual((response.status_code, response['X-Frame-Options']), (200, 'SAMEORIGIN'))

    def test_form_template_preview(self):
        mailing_list = MailingListFactory()
        response = self.client.get(reverse('lists:preview_form_template', args=[mailing_list.pk, 'subscribe']))
        self.assertEqual((response.status_code, response['X-Frame-Options']), (200, 'SAMEORIGIN'))


class LogOutTests(AuthenticatedTestCase):
    """Django 5.0 refuses to log out on a GET, which is what a link sends."""

    def test_menu_has_a_button(self):
        response = self.client.get(reverse('campaigns:campaigns'))
        self.assertContains(response, '<form method="post" action="%s">' % reverse('logout'))
        self.assertNotContains(response, 'href="%s"' % reverse('logout'))

    def test_button_logs_out(self):
        self.client.post(reverse('logout'))
        self.assertNotIn('_auth_user_id', self.client.session)


class TimeZoneTests(TestCase):
    """
    Django 5.0 dropped pytz. Its zones still load, but a time typed into a form
    gets the offset the city had before time zones, 3:06 in Sao Paulo.
    """

    def test_scheduled_time_is_in_the_users_zone(self):
        user = UserFactory(timezone='America/Sao_Paulo')
        self.client.login(username=user.username, password='123')
        campaign = CampaignFactory(campaign_type=CampaignTypes.REGULAR)
        self.client.post(reverse('campaigns:schedule_campaign', args=[campaign.pk]),
                         {'send_date': '2050-07-01 09:00'})
        campaign = Campaign.objects.get(pk=campaign.pk)
        self.assertEqual(campaign.send_date, datetime.datetime(2050, 7, 1, 12, tzinfo=datetime.timezone.utc))


class RateLimitTests(TestCase):
    """django-ratelimit 4 answers 403 unless told not to. These pages show a message."""

    def setUp(self):
        cache.clear()
        self.addCleanup(cache.clear)
        self.mailing_list = MailingListFactory()

    def check(self, name, allowed):
        url = reverse(name, args=[self.mailing_list.uuid])
        for _ in range(allowed):
            response = self.client.post(url, {'email': 'not an address'})
            self.assertNotContains(response, 'Too many requests')
        response = self.client.post(url, {'email': 'not an address'})
        self.assertContains(response, 'Too many requests')

    def test_subscribe(self):
        self.check('subscribers:subscribe', 10)

    def test_unsubscribe(self):
        self.check('subscribers:unsubscribe_manual', 5)


class SubscriberSaveTests(TestCase):
    """Django 4.2 passes update_fields as a set from update_or_create()."""

    def test_update_or_create_with_a_new_domain(self):
        subscriber = SubscriberFactory(email='ana@one.example.com')
        Subscriber.objects.update_or_create(pk=subscriber.pk, defaults={'email': 'ana@two.example.com'})
        subscriber = Subscriber.objects.get(pk=subscriber.pk)
        self.assertEqual((subscriber.email, subscriber.domain.name), ('ana@two.example.com', '@two.example.com'))


MANIFEST = 'django.contrib.staticfiles.storage.ManifestStaticFilesStorage'


@skipIf(django.VERSION < (4, 2), 'STORAGES came with Django 4.2')
class CollectStaticTests(SimpleTestCase):
    """
    Django 4.0 started to follow source map comments in style sheets, and stops
    when a map is missing. The Heroku settings collect files this way.
    """

    def test_every_file_a_style_sheet_names_is_there(self):
        folder = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, folder)
        storages = {
            'default': {'BACKEND': 'django.core.files.storage.FileSystemStorage'},
            'staticfiles': {'BACKEND': MANIFEST},
        }
        with override_settings(STATIC_ROOT=folder, STORAGES=storages):
            call_command(collectstatic.Command(), interactive=False, verbosity=0)
