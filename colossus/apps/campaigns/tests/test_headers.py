from email.header import decode_header, make_header

from django.contrib.sites.models import Site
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
    def send(self, name):
        mailing_list = MailingListFactory(name=name)
        SubscriberFactory(mailing_list=mailing_list)
        campaign = CampaignFactory(campaign_type=CampaignTypes.REGULAR, mailing_list=mailing_list)
        EmailFactory(campaign=campaign, from_email='a@example.com', subject='Hello', content='Hi')
        send_campaign(campaign)
        list_id = '<%s.list-id.%s>' % (mailing_list.uuid, Site.objects.get_current().domain)
        return list_id, mail.outbox[0].message()

    def test_list_id_and_list_post(self):
        list_id, message = self.send('News')
        self.assertEqual(message['List-ID'], 'News %s' % list_id)
        self.assertEqual(message['List-Post'], 'NO')

    def test_the_id_stays_readable_whatever_the_list_is_called(self):
        """Only the name may be encoded. Mail programs look for the part in <>."""
        for name in ('Café da manhã', 'News, daily', 'é' * 100):
            with self.subTest(name=name):
                mail.outbox = []
                list_id, message = self.send(name)
                encoded, _, found = message['List-ID'].rpartition(' ')
                self.assertEqual(found, list_id)
                self.assertEqual(str(make_header(decode_header(encoded))).strip('"'), name)
