import datetime
from unittest import mock

from django.core import mail
from django.urls import reverse
from django.utils import timezone

from colossus.apps.campaigns.constants import CampaignStatus, CampaignTypes
from colossus.apps.campaigns.models import Campaign
from colossus.apps.campaigns.tasks import send_scheduled_campaigns_task
from colossus.apps.campaigns.tests.factories import (
    CampaignFactory, EmailFactory,
)
from colossus.apps.subscribers.tests.factories import SubscriberFactory
from colossus.test.testcases import AuthenticatedTestCase, TestCase


class SendScheduledCampaignsTests(TestCase):
    def schedule(self, **offset):
        subscriber = SubscriberFactory()
        campaign = CampaignFactory(
            campaign_type=CampaignTypes.REGULAR,
            mailing_list=subscriber.mailing_list,
            status=CampaignStatus.SCHEDULED,
            send_date=timezone.now() + datetime.timedelta(**offset),
        )
        EmailFactory(campaign=campaign, from_email='a@example.com', subject='Hello', content='Hi')
        return campaign

    def status(self, campaign):
        return Campaign.objects.get(pk=campaign.pk).status

    def test_a_campaign_waits_for_its_time(self):
        campaign = self.schedule(days=3)
        send_scheduled_campaigns_task()
        self.assertEqual(self.status(campaign), CampaignStatus.SCHEDULED)
        self.assertEqual(mail.outbox, [])

    def test_a_campaign_goes_out_once_its_time_has_come(self):
        campaign = self.schedule(minutes=-1)
        send_scheduled_campaigns_task()
        self.assertEqual(self.status(campaign), CampaignStatus.SENT)
        self.assertIn('Hello', [message.subject for message in mail.outbox])

    def test_one_that_is_taken_back_at_the_last_moment_stays(self):
        """While the first one goes out, somebody changes their mind about the others."""
        first, draft, later = (self.schedule(minutes=-minutes) for minutes in (3, 2, 1))
        next_week = timezone.now() + datetime.timedelta(days=7)
        send = Campaign.send

        def send_and_change(campaign, *args, **kwargs):
            if campaign.pk == first.pk:
                Campaign.objects.filter(pk=draft.pk).update(status=CampaignStatus.DRAFT)
                Campaign.objects.filter(pk=later.pk).update(send_date=next_week)
            return send(campaign, *args, **kwargs)

        with mock.patch.object(Campaign, 'send', send_and_change):
            send_scheduled_campaigns_task()
        self.assertEqual(self.status(first), CampaignStatus.SENT)
        self.assertEqual(self.status(draft), CampaignStatus.DRAFT)
        self.assertEqual(self.status(later), CampaignStatus.SCHEDULED)

    def test_one_that_fails_does_not_hold_up_the_next(self):
        broken, fine = self.schedule(minutes=-2), self.schedule(minutes=-1)
        Campaign.objects.filter(pk=broken.pk).update(mailing_list=None)
        with self.assertLogs('colossus.apps.campaigns.tasks', 'ERROR'):
            send_scheduled_campaigns_task()
        self.assertEqual(self.status(fine), CampaignStatus.SENT)


class ScheduleFormTests(AuthenticatedTestCase):
    def test_an_empty_date_is_a_form_error(self):
        campaign = CampaignFactory(campaign_type=CampaignTypes.REGULAR)
        response = self.client.post(reverse('campaigns:schedule_campaign', args=[campaign.pk]), {'send_date': ''})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(Campaign.objects.get(pk=campaign.pk).status, CampaignStatus.DRAFT)
