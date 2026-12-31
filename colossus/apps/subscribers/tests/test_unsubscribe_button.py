from django.core.cache import cache
from django.test import Client
from django.urls import reverse

from colossus.apps.accounts.tests.factories import UserFactory
from colossus.apps.campaigns.tests.factories import CampaignFactory
from colossus.apps.subscribers.constants import ActivityTypes, Status
from colossus.apps.subscribers.models import Subscriber
from colossus.apps.subscribers.tests.factories import SubscriberFactory
from colossus.test.testcases import TestCase


class UnsubscribeButtonTests(TestCase):
    """
    The button Gmail shows next to the sender's name. The mail service sends
    the POST from its own servers (RFC 8058).
    """
    def setUp(self):
        cache.clear()
        self.client = Client(enforce_csrf_checks=True)

    def press(self, subscriber):
        url = reverse('subscribers:unsubscribe', kwargs={
            'mailing_list_uuid': subscriber.mailing_list.uuid,
            'subscriber_uuid': subscriber.uuid,
            'campaign_uuid': CampaignFactory().uuid,
        })
        return self.client.post(url, {'List-Unsubscribe': 'One-Click'})

    def test_button(self):
        subscriber = SubscriberFactory(status=Status.SUBSCRIBED)
        self.assertEqual(self.press(subscriber).status_code, 200)
        subscriber.refresh_from_db()
        self.assertEqual(subscriber.status, Status.UNSUBSCRIBED)

    def test_a_second_press_changes_nothing(self):
        subscriber = SubscriberFactory(status=Status.SUBSCRIBED)
        self.press(subscriber)
        self.assertEqual(self.press(subscriber).status_code, 200)
        self.assertEqual(subscriber.activities.filter(activity_type=ActivityTypes.UNSUBSCRIBED).count(), 1)

    def test_many_people_with_the_same_mail_service(self):
        for number in range(12):
            self.assertEqual(self.press(SubscriberFactory(status=Status.SUBSCRIBED)).status_code, 200)
        self.assertFalse(Subscriber.objects.filter(status=Status.SUBSCRIBED).exists())


class UnsubscribeLinkTests(TestCase):
    def test_a_program_that_checks_links_takes_nobody_off_the_list(self):
        cache.clear()
        subscriber = SubscriberFactory(status=Status.SUBSCRIBED)
        url = reverse('subscribers:unsubscribe', kwargs={
            'mailing_list_uuid': subscriber.mailing_list.uuid,
            'subscriber_uuid': subscriber.uuid,
            'campaign_uuid': CampaignFactory().uuid,
        })
        self.client.head(url)
        subscriber.refresh_from_db()
        self.assertEqual(subscriber.status, Status.SUBSCRIBED)

        self.assertEqual(self.client.get(url).status_code, 302)
        subscriber.refresh_from_db()
        self.assertEqual(subscriber.status, Status.UNSUBSCRIBED)


class UnsubscribeFormTests(TestCase):
    def test_other_capital_letters(self):
        subscriber = SubscriberFactory(email='Ann@example.com', status=Status.SUBSCRIBED)
        url = reverse('subscribers:unsubscribe_manual', args=[subscriber.mailing_list.uuid])
        self.assertEqual(self.client.post(url, {'email': 'ann@example.com'}).status_code, 302)
        subscriber.refresh_from_db()
        self.assertEqual(subscriber.status, Status.UNSUBSCRIBED)


class ActivityListTests(TestCase):
    def test_names_are_text(self):
        subscriber = SubscriberFactory()
        subscriber.create_activity(ActivityTypes.UNSUBSCRIBED, campaign=CampaignFactory(name='<b>R&D</b>'))
        self.client.force_login(UserFactory())
        url = reverse('lists:subscriber', args=[subscriber.mailing_list_id, subscriber.pk])
        self.assertContains(self.client.get(url), '&lt;b&gt;R&amp;D&lt;/b&gt;')
