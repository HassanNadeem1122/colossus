import datetime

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


class ScheduleFormTests(AuthenticatedTestCase):
    def test_an_empty_date_is_a_form_error(self):
        campaign = CampaignFactory(campaign_type=CampaignTypes.REGULAR)
        response = self.client.post(reverse('campaigns:schedule_campaign', args=[campaign.pk]), {'send_date': ''})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(Campaign.objects.get(pk=campaign.pk).status, CampaignStatus.DRAFT)
