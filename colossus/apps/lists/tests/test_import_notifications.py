from django.core.files.base import ContentFile
from django.urls import reverse

from colossus.apps.lists.constants import ImportStatus, ImportStrategies
from colossus.apps.lists.models import SubscriberImport
from colossus.apps.lists.tasks import import_subscribers
from colossus.apps.lists.tests.factories import MailingListFactory
from colossus.apps.notifications.constants import Actions
from colossus.apps.notifications.models import Notification
from colossus.apps.subscribers.tests.factories import SubscriberFactory
from colossus.test.testcases import AuthenticatedTestCase


class ImportNotificationTests(AuthenticatedTestCase):
    def setUp(self):
        super().setUp()
        self.mailing_list = MailingListFactory(name='News & more')

    def run_import(self, text, **options):
        import_ = SubscriberImport(
            user=self.user, mailing_list=self.mailing_list, status=ImportStatus.QUEUED, **options
        )
        import_.set_columns_mapping({0: 'email'})
        import_.file.save('people.csv', ContentFile(text), save=True)
        self.addCleanup(import_.file.delete, save=False)
        import_subscribers(import_.pk)

    def read_pages(self):
        page = self.client.get(reverse('notifications:notifications'))
        bell = self.client.get(reverse('notifications:unread'))
        self.assertEqual((page.status_code, bell.status_code), (200, 200))
        return page.content.decode(), bell.json()['html']

    def test_a_finished_import(self):
        self.run_import('email\nana@example.com\nbo@example.com\n')
        for html in self.read_pages():
            self.assertIn('2 created, 0 updated, and 0 ignored to list News &amp; more', html)

    def test_an_import_that_only_updates(self):
        SubscriberFactory(mailing_list=self.mailing_list, email='ana@example.com')
        self.run_import('email\nana@example.com\nbo@example.com\n', strategy=ImportStrategies.UPDATE)
        for html in self.read_pages():
            self.assertIn('0 created, 1 updated, and 1 ignored', html)

    def test_a_failed_import(self):
        with self.assertLogs('colossus.apps.lists.tasks', 'ERROR'):
            self.run_import('email\nnot-an-address\n')
        for html in self.read_pages():
            self.assertIn('trying to import subscribers to list News &amp; more', html)

    def test_plain_text_from_before(self):
        """Every import until now saved a sentence, and those rows are still there."""
        text = 'The subscriber import "1" completed with success. 1 created, 0 updated, 0 <b>skipped</b>.'
        Notification.objects.create(user=self.user, action=Actions.IMPORT_COMPLETED, text=text)
        for html in self.read_pages():
            self.assertIn('1 created, 0 updated, 0 &lt;b&gt;skipped&lt;/b&gt;.', html)

    def test_the_list_is_gone(self):
        text = '{"mailing_list_id": 0, "created": 1, "updated": 0, "ignored": 0}'
        Notification.objects.create(user=self.user, action=Actions.IMPORT_COMPLETED, text=text)
        for html in self.read_pages():
            self.assertIn('no longer exists', html)
