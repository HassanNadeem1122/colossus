from django.urls import reverse

from colossus.apps.lists.tests.factories import MailingListFactory
from colossus.apps.subscribers.tests.factories import SubscriberFactory
from colossus.test.testcases import AuthenticatedTestCase


class AddSubscriberTests(AuthenticatedTestCase):
    def setUp(self):
        super().setUp()
        self.mailing_list = MailingListFactory()
        self.url = reverse('lists:new_subscriber', args=[self.mailing_list.pk])

    def test_an_address_already_on_the_list(self):
        SubscriberFactory(email='ana@example.com', mailing_list=self.mailing_list)
        for email in ('ana@example.com', 'Ana@Example.com'):
            response = self.client.post(self.url, {'email': email, 'name': 'Ana'})
            self.assertContains(response, 'already on this list')
        self.assertEqual(self.mailing_list.subscribers.count(), 1)

    def test_an_address_on_another_list(self):
        SubscriberFactory(email='ana@example.com', mailing_list=MailingListFactory())
        self.client.post(self.url, {'email': 'ana@example.com', 'name': 'Ana'})
        self.assertEqual(self.mailing_list.subscribers.count(), 1)
