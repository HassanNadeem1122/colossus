from django.core import mail

from colossus.apps.campaigns.api import send_campaign
from colossus.apps.campaigns.constants import CampaignTypes
from colossus.apps.campaigns.tests.factories import (
    CampaignFactory, EmailFactory,
)
from colossus.apps.lists.tests.factories import MailingListFactory
from colossus.apps.subscribers.tests.factories import SubscriberFactory
from colossus.test.testcases import TestCase


class ListHeadersTests(TestCase):
    def test_list_id_and_list_post(self):
        mailing_list = MailingListFactory(name='News')
        SubscriberFactory(mailing_list=mailing_list)
        campaign = CampaignFactory(campaign_type=CampaignTypes.REGULAR, mailing_list=mailing_list)
        EmailFactory(campaign=campaign, from_email='a@example.com', subject='Hello', content='Hi')
        send_campaign(campaign)
        message = mail.outbox[0].message()
        self.assertEqual(message['List-ID'], 'News <%s.list-id.example.com>' % mailing_list.uuid)
        self.assertEqual(message['List-Post'], 'NO')
