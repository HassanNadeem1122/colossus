"""
Sending to a real mail server, one that behaves the way they do in the wild.
"""
import base64
import datetime
import importlib
import socketserver
import threading
from smtplib import (
    SMTPDataError, SMTPRecipientsRefused, SMTPSenderRefused,
    SMTPServerDisconnected,
)
from unittest import mock

from django.apps import apps
from django.test import SimpleTestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from colossus.apps.campaigns.api import is_hang_up
from colossus.apps.campaigns.constants import CampaignStatus
from colossus.apps.campaigns.models import Campaign, Link
from colossus.apps.campaigns.tasks import send_campaign_task
from colossus.apps.campaigns.tests.factories import (
    CampaignFactory, EmailFactory, LinkFactory,
)
from colossus.apps.lists.tests.factories import MailingListFactory
from colossus.apps.subscribers.constants import ActivityTypes, Status
from colossus.apps.subscribers.models import Activity, Subscriber
from colossus.apps.subscribers.tests.factories import SubscriberFactory
from colossus.test.testcases import AuthenticatedTestCase, TestCase

TEMPLATE = '<html><body>{% block content %}{% endblock %}</body></html>'


class MailHandler(socketserver.StreamRequestHandler):
    def say(self, text):
        self.wfile.write(text.encode() + b'\r\n')

    def handle(self):
        self.server.connections += 1
        if self.server.connections > self.server.connection_limit:
            return self.say(self.server.refusal)
        self.say('220 ready')
        messages = 0
        for line in self.rfile:
            command = line[:4].upper()
            if command == b'EHLO' and self.server.login:
                self.say('250-hello')
                self.say('250 AUTH PLAIN')
                continue
            if command == b'AUTH':
                name, password = base64.b64decode(line.split()[2]).decode().split('\0')[1:]
                self.say('235 ok' if (name, password) == self.server.login else '535 wrong password')
                continue
            if command == b'MAIL' and messages == self.server.message_limit:
                return self.say('421 too many messages on this connection')
            if command == b'RCPT':
                recipient = line.decode().split('<')[1].split('>')[0]
            if command == b'DATA':
                self.say('354 go on')
                while self.rfile.readline() != b'.\r\n':
                    pass
                messages += 1
                self.server.received.append(recipient)
            self.say('250 ok')


class MailServer(socketserver.ThreadingTCPServer):
    daemon_threads = True

    def __init__(self, message_limit=1000, connection_limit=1000, refusal='421 busy', login=None):
        super().__init__(('127.0.0.1', 0), MailHandler)
        self.message_limit = message_limit
        self.connection_limit = connection_limit
        self.refusal = refusal
        self.login = login
        self.connections = 0
        self.received = []

    def __enter__(self):
        threading.Thread(target=self.serve_forever, kwargs={'poll_interval': 0.01}, daemon=True).start()
        return self

    def __exit__(self, *args):
        self.shutdown()
        super().__exit__(*args)

    def settings(self):
        return override_settings(
            EMAIL_BACKEND='django.core.mail.backends.smtp.EmailBackend',
            EMAIL_HOST='127.0.0.1',
            EMAIL_PORT=self.server_address[1],
            EMAIL_USE_TLS=False,
            EMAIL_HOST_USER='',
            EMAIL_HOST_PASSWORD='',
        )


class SendingTestCase(AuthenticatedTestCase):
    def create_campaign(self, subscribers, content='<a href="{{ unsub }}">Unsubscribe</a>', **kwargs):
        mailing_list = MailingListFactory()
        campaign = CampaignFactory(mailing_list=mailing_list, **kwargs)
        email = EmailFactory(campaign=campaign, from_email='a@example.com', subject='Hi', template_content=TEMPLATE)
        email.set_blocks({'content': content})
        email.save()
        for number in range(subscribers):
            SubscriberFactory(
                mailing_list=mailing_list, email='s%d.%d@example.com' % (mailing_list.pk, number), name='',
                status=Status.SUBSCRIBED
            )
        return campaign

    def status(self, campaign):
        return Campaign.objects.get(pk=campaign.pk).status


class MailServerHangsUpTests(SendingTestCase):
    def test_everybody_gets_the_campaign(self):
        campaign = self.create_campaign(subscribers=25)
        with MailServer(message_limit=10) as server, server.settings():
            campaign.send()
        self.assertEqual(len(server.received), 25)
        self.assertEqual(len(set(server.received)), 25)
        self.assertEqual(server.connections, 3)
        self.assertEqual(self.status(campaign), CampaignStatus.SENT)

    def test_a_server_that_stays_away_pauses_the_campaign(self):
        campaign = self.create_campaign(subscribers=25)
        with MailServer(message_limit=10, connection_limit=1) as server, server.settings():
            with self.assertLogs('colossus.apps.campaigns.api', 'ERROR') as logs:
                campaign.send()
        self.assertEqual(len(server.received), 10)
        self.assertEqual(len(logs.records), 1)
        self.assertEqual(self.status(campaign), CampaignStatus.PAUSED)

        page = self.client.get(reverse('campaigns:campaign_detail', args=[campaign.pk]))
        self.assertContains(page, 'Sending stopped after 10 of 25 subscribers.')

        with MailServer(message_limit=100) as second, second.settings():
            self.client.post(reverse('campaigns:send_campaign', args=[campaign.pk]))
        self.assertEqual(len(second.received), 15)
        self.assertEqual(len(set(server.received + second.received)), 25)
        self.assertEqual(self.status(campaign), CampaignStatus.SENT)

    def test_a_server_that_says_no_to_the_second_connection(self):
        """It isn't always a 421. A full server or a login limit has other numbers."""
        for refusal in ('450 try later', '454 temporary problem', '535 too many logins', '554 no service'):
            with self.subTest(refusal=refusal):
                Subscriber.objects.all().delete()
                campaign = self.create_campaign(subscribers=25)
                with MailServer(message_limit=10, connection_limit=1, refusal=refusal) as server, server.settings():
                    with self.assertLogs('colossus.apps.campaigns.api', 'ERROR') as logs:
                        campaign.send()
                self.assertEqual(len(server.received), 10)
                self.assertEqual(len(logs.records), 1)
                self.assertEqual(self.status(campaign), CampaignStatus.PAUSED)

                with MailServer() as second, second.settings():
                    Campaign.objects.get(pk=campaign.pk).send()
                self.assertEqual(len(second.received), 15)
                self.assertEqual(len(set(server.received + second.received)), 25)

    def test_no_server_at_all(self):
        campaign = self.create_campaign(subscribers=1)
        with MailServer(message_limit=1) as server:
            settings = server.settings()
        with settings, self.assertLogs('colossus.apps.campaigns.api', 'ERROR'):
            campaign.send()
        self.assertEqual(self.status(campaign), CampaignStatus.PAUSED)


class OwnMailServerTests(SendingTestCase):
    """A mailing list can have a mail server of its own."""
    def use(self, mailing_list, server, password='secret'):
        return self.client.post(reverse('lists:smtp', args=[mailing_list.pk]), {
            'smtp_host': '127.0.0.1', 'smtp_port': server.server_address[1],
            'smtp_username': 'ann', 'smtp_password': password,
        })

    def test_a_campaign(self):
        campaign, other = self.create_campaign(subscribers=3), self.create_campaign(subscribers=2)
        with MailServer(login=('ann', 'secret')) as own, MailServer() as default, default.settings():
            self.assertEqual(self.use(campaign.mailing_list, own).status_code, 302)
            Campaign.objects.get(pk=campaign.pk).send()
            self.assertEqual((len(own.received), len(default.received)), (3, 0))
            Campaign.objects.get(pk=other.pk).send()
            self.assertEqual((len(own.received), len(default.received)), (3, 2))

    def test_a_password_that_was_changed_pauses_the_campaign(self):
        campaign = self.create_campaign(subscribers=3)
        with MailServer(login=('ann', 'secret')) as own, MailServer() as default, default.settings():
            self.use(campaign.mailing_list, own)
            own.login = ('ann', 'new')
            with self.assertLogs('colossus.apps.campaigns.api', 'ERROR'):
                Campaign.objects.get(pk=campaign.pk).send()
            self.assertEqual(self.status(campaign), CampaignStatus.PAUSED)
            self.use(campaign.mailing_list, own, 'new')
            Campaign.objects.get(pk=campaign.pk).send()
            self.assertEqual((len(own.received), len(default.received)), (3, 0))

    def test_welcome_and_test_emails(self):
        campaign = self.create_campaign(subscribers=1)
        with MailServer(login=('ann', 'secret')) as own, MailServer() as default, default.settings():
            self.use(campaign.mailing_list, own)
            campaign.mailing_list.refresh_from_db()
            campaign.mailing_list.get_welcome_email_template().send('new@example.com')
            self.client.post(reverse('campaigns:campaign_test_email', args=[campaign.pk]), {'email': 'me@example.com'})
            self.assertEqual((own.received, default.received), (['new@example.com', 'me@example.com'], []))

    def test_a_test_email_that_fails_says_so(self):
        campaign = self.create_campaign(subscribers=1)
        with MailServer() as gone:
            settings = gone.settings()
        with settings:
            response = self.client.post(
                reverse('campaigns:campaign_test_email', args=[campaign.pk]), {'email': 'me@example.com'}
            )
        self.assertContains(response, 'The test email could not be sent')

    def test_without_a_mail_server_nothing_leaves(self):
        """With the console as the site's way to send, a list must not send for real."""
        campaign = self.create_campaign(subscribers=1)
        with MailServer(login=('ann', 'secret')) as own:
            self.use(campaign.mailing_list, own)
            Campaign.objects.get(pk=campaign.pk).send()
            self.assertEqual(own.received, [])


class HangUpTests(SimpleTestCase):
    def test_lost_connections(self):
        for error in (
            SMTPServerDisconnected('gone'),
            SMTPSenderRefused(421, b'too many', 'a@example.com'),
            SMTPDataError(421, b'too many'),
            SMTPRecipientsRefused({'a@example.com': (421, b'too many')}),
            ConnectionResetError(),
            TimeoutError(),
        ):
            with self.subTest(error=error):
                self.assertTrue(is_hang_up(error))

    def test_refused_messages(self):
        for error in (
            SMTPSenderRefused(550, b'no', 'a@example.com'),
            SMTPDataError(554, b'spam'),
            SMTPRecipientsRefused({'a@example.com': (550, b'no such user')}),
            ValueError('Invalid address'),
        ):
            with self.subTest(error=error):
                self.assertFalse(is_hang_up(error))


class SendTwiceTests(SendingTestCase):
    def test_two_clicks_queue_one_job(self):
        campaign = self.create_campaign(subscribers=1)
        with mock.patch('colossus.apps.campaigns.models.send_campaign_task.delay') as delay:
            for click in range(2):
                self.client.post(reverse('campaigns:send_campaign', args=[campaign.pk]))
        delay.assert_called_once_with(campaign.pk)

    def test_two_copies_of_the_job_send_once(self):
        campaign = self.create_campaign(subscribers=1, status=CampaignStatus.QUEUED)
        with mock.patch('colossus.apps.campaigns.tasks.send_campaign') as send:
            send_campaign_task(campaign.pk)
            with self.assertLogs('colossus.apps.campaigns.tasks', 'WARNING'):
                send_campaign_task(campaign.pk)
        self.assertEqual(send.call_count, 1)

    def test_a_stopped_worker(self):
        """A worker that is killed can't change the status."""
        campaign = self.create_campaign(subscribers=1, status=CampaignStatus.DELIVERING, send_date=timezone.now())
        self.assertFalse(campaign.send())

        long_ago = timezone.now() - datetime.timedelta(minutes=11)
        Campaign.objects.filter(pk=campaign.pk).update(send_date=long_ago, create_date=long_ago)
        subscriber = Subscriber.objects.get()
        sent = subscriber.create_activity(ActivityTypes.SENT, email=campaign.email)
        self.assertFalse(campaign.send())

        Activity.objects.filter(pk=sent.pk).update(date=long_ago)
        self.assertTrue(campaign.send())
        self.assertEqual(self.status(campaign), CampaignStatus.SENT)

    def test_a_job_that_waited_long_is_not_stopped_once_it_runs(self):
        campaign = self.create_campaign(subscribers=1, status=CampaignStatus.QUEUED)
        long_ago = timezone.now() - datetime.timedelta(minutes=11)
        Campaign.objects.filter(pk=campaign.pk).update(send_date=long_ago, create_date=long_ago)
        with mock.patch('colossus.apps.campaigns.tasks.send_campaign') as send:
            send.side_effect = lambda claimed: self.assertFalse(Campaign.objects.get(pk=claimed.pk).can_start)
            send_campaign_task(campaign.pk)
        send.assert_called_once()

    def test_a_worker_that_comes_back_stops(self):
        """
        It hung on the network, somebody sent the campaign on, and then it woke up.
        """
        campaign = self.create_campaign(subscribers=5)
        long_ago = timezone.now() - datetime.timedelta(minutes=11)

        def send_on():
            if len(server.received) == 2:
                claimed = Campaign.objects.filter(pk=campaign.pk)
                claimed.update(send_date=long_ago, create_date=long_ago)
                Activity.objects.filter(activity_type=ActivityTypes.SENT).update(date=long_ago)
                with mock.patch('colossus.apps.campaigns.models.send_campaign_task.delay'):
                    resumed.append(Campaign.objects.get(pk=campaign.pk).send())

        resumed = []
        real = Subscriber.create_activity

        def create_activity(subscriber, *args, **kwargs):
            activity = real(subscriber, *args, **kwargs)
            send_on()
            return activity

        with MailServer() as server, server.settings(), \
                mock.patch.object(Subscriber, 'create_activity', create_activity), \
                self.assertLogs('colossus.apps.campaigns.api', 'WARNING'):
            campaign.send()
            self.assertEqual(resumed, [True])
            self.assertEqual(len(server.received), 2)
            self.assertEqual(self.status(campaign), CampaignStatus.QUEUED)
        with MailServer() as second, second.settings():
            send_campaign_task(campaign.pk)
        self.assertEqual(len(second.received), 3)
        self.assertEqual(len(set(server.received + second.received)), 5)
        self.assertEqual(self.status(campaign), CampaignStatus.SENT)

    def test_a_sent_campaign_stays_sent(self):
        campaign = self.create_campaign(subscribers=1, status=CampaignStatus.SENT)
        self.assertFalse(campaign.send())


class LinksWithParametersTests(SendingTestCase):
    def test_a_click_arrives_at_the_same_address(self):
        content = '<a href="https://shop.example/?a=1&amp;b=2&copy=3">Shop</a> <a href="{{ unsub }}">Unsubscribe</a>'
        self.create_campaign(subscribers=1, content=content).send()
        link, subscriber = Link.objects.get(), Subscriber.objects.get()
        response = self.client.get(reverse('subscribers:click', args=[link.uuid, subscriber.uuid]))
        self.assertEqual(response['Location'], 'https://shop.example/?a=1&b=2&copy=3')

    def test_a_link_corrected_during_a_pause_stays_corrected(self):
        content = ('<a href="https://shop.example/typo">Shop</a> <a href="https://blog.example/">Blog</a> '
                   '<a href="{{ unsub }}">Unsubscribe</a>')
        campaign = self.create_campaign(subscribers=3, content=content)
        with MailServer(message_limit=1, connection_limit=1) as server, server.settings():
            with self.assertLogs('colossus.apps.campaigns.api', 'ERROR'):
                campaign.send()
        Link.objects.filter(index=0).update(url='https://shop.example/fixed')
        with MailServer() as second, second.settings():
            Campaign.objects.get(pk=campaign.pk).send()
        self.assertEqual(len(second.received), 2)
        self.assertEqual(
            list(Link.objects.order_by('index').values_list('url', flat=True)),
            ['https://shop.example/fixed', 'https://blog.example/']
        )

    def test_links_from_before(self):
        link = LinkFactory(url='https://shop.example/?a=1&amp;b=2')
        other = LinkFactory(url='https://shop.example/?a=1&b=2')
        importlib.import_module('colossus.apps.campaigns.migrations.0005_link_ampersands').repair(apps, None)
        link.refresh_from_db()
        other.refresh_from_db()
        self.assertEqual(link.url, 'https://shop.example/?a=1&b=2')
        self.assertEqual(other.url, link.url)


class RatesAfterAPauseTests(SendingTestCase):
    def test_people_who_left_in_between_still_count(self):
        campaign = self.create_campaign(subscribers=6)
        with MailServer(message_limit=4, connection_limit=1) as server, server.settings():
            with self.assertLogs('colossus.apps.campaigns.api', 'ERROR'):
                campaign.send()
        Subscriber.objects.filter(email=server.received[0]).update(status=Status.UNSUBSCRIBED)
        with MailServer() as second, second.settings():
            Campaign.objects.get(pk=campaign.pk).send()
        self.assertEqual(len(server.received + second.received), 6)
        self.assertEqual(Campaign.objects.get(pk=campaign.pk).recipients_count, 6)


class NobodyWasSentYetTests(TestCase):
    def test_rates(self):
        mailing_list = MailingListFactory()
        mailing_list.update_open_and_click_rate()
        self.assertEqual((mailing_list.update_open_rate(), mailing_list.update_click_rate()), (0.0, 0.0))
