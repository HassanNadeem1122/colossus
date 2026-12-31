import logging
import re
from email.header import Header
from smtplib import (
    SMTPException, SMTPRecipientsRefused, SMTPResponseException,
    SMTPServerDisconnected,
)

from django.contrib.sites.shortcuts import get_current_site
from django.core.mail import EmailMultiAlternatives
from django.utils import timezone
from django.utils.translation import gettext as _

import html2text

from colossus.apps.campaigns.constants import CampaignStatus
from colossus.apps.subscribers.constants import ActivityTypes
from colossus.utils import get_absolute_url, quote_name

logger = logging.getLogger(__name__)


def get_test_email_context(**kwargs):
    if 'sub' not in kwargs:
        kwargs['sub'] = '#'
    if 'unsub' not in kwargs:
        kwargs['unsub'] = '#'
    if 'name' not in kwargs:
        kwargs['name'] = '<< Test Name >>'
    if 'uuid' not in kwargs:
        kwargs['uuid'] = '[SUBSCRIBER_UUID]'
    return kwargs


def send_campaign_email(email, context, to, connection=None, is_test=False):
    if isinstance(to, str):
        to = [to, ]

    subject = email.subject
    if is_test:
        subject = '[%s] %s' % (_('Test'), subject)

    rich_text_message = email.render(context)
    plain_text_message = html2text.html2text(rich_text_message, bodywidth=2000)

    # Remove track open from plain text version
    plain_text_message = re.sub(r'(!\[\]\(https?://.*/track/open/.*/\)\n\n)', '', plain_text_message, 1)

    headers = dict()
    if not is_test:
        # Django would encode the whole header, and mail programs couldn't find the id.
        name = quote_name(email.campaign.mailing_list.name)
        headers['List-ID'] = '%s <%s.list-id.%s>' % (
            name if name.isascii() else Header(name, 'utf-8').encode(linesep=''),
            email.campaign.mailing_list.uuid,
            context['domain']
        )
        headers['List-Post'] = 'NO'
        headers['List-Unsubscribe-Post'] = 'List-Unsubscribe=One-Click'

        list_subscribe_header = ['<%s>' % context['sub']]
        list_unsubscribe_header = ['<%s>' % context['unsub']]
        if email.campaign.mailing_list.list_manager:
            list_subscribe_header.append('<mailto:%s?subject=subscribe>' % email.campaign.mailing_list.list_manager)
            list_unsubscribe_header.append(
                '<mailto:%s?subject=unsubscribe>' % email.campaign.mailing_list.list_manager
            )

        headers['List-Subscribe'] = ', '.join(list_subscribe_header)
        headers['List-Unsubscribe'] = ', '.join(list_unsubscribe_header)

    message = EmailMultiAlternatives(
        subject=subject,
        body=plain_text_message,
        from_email=email.get_from(),
        to=to,
        connection=connection,
        headers=headers
    )
    message.attach_alternative(rich_text_message, 'text/html')

    try:
        try:
            message.send(fail_silently=False)
        except (SMTPException, OSError) as error:
            if connection is None or not is_hang_up(error):
                raise
            # Many mail servers close the connection after a number of messages.
            connect_again(connection)
            message.send(fail_silently=False)
        return True
    except (SMTPException, ValueError) as error:  # Django raises ValueError for an address it can't read
        if connection is not None and is_hang_up(error):
            raise
        logger.exception('Could not send email "%s".' % email.uuid)
        return False


def connect_again(connection):
    """
    A server can refuse the new connection with any number, for example 454
    for too many logins. That says nothing about the message, so it must not
    look like one that was refused.
    """
    try:
        connection.close()
        connection.open()
    except SMTPException as error:
        raise SMTPServerDisconnected('The mail server refused a new connection: %s' % error) from error


def is_hang_up(error):
    """
    Tell a lost connection from a message that was refused. After a lost
    connection every other message would fail too.
    """
    if isinstance(error, SMTPRecipientsRefused):
        return any(answer[0] == 421 for answer in error.recipients.values())
    if isinstance(error, SMTPResponseException):
        return error.smtp_code == 421
    return isinstance(error, SMTPServerDisconnected) or (
        isinstance(error, OSError) and not isinstance(error, SMTPException)
    )


def send_campaign_email_subscriber(email, subscriber, site, connection=None):
    unsubscribe_absolute_url = get_absolute_url('subscribers:unsubscribe', kwargs={
        'mailing_list_uuid': email.campaign.mailing_list.uuid,
        'subscriber_uuid': subscriber.uuid,
        'campaign_uuid': email.campaign.uuid
    })
    subscribe_absolute_url = get_absolute_url('subscribers:subscribe', kwargs={
        'mailing_list_uuid': email.campaign.mailing_list.uuid
    })
    context = {
        'domain': site.domain,
        'uuid': subscriber.uuid,
        'name': subscriber.name,
        'sub': subscribe_absolute_url,
        'unsub': unsubscribe_absolute_url
    }
    return send_campaign_email(email, context, subscriber.get_email(), connection)


def send_campaign_email_test(email, recipient_list):
    if email.campaign.mailing_list is not None:
        unsubscribe_absolute_url = get_absolute_url('subscribers:unsubscribe_manual', kwargs={
            'mailing_list_uuid': email.campaign.mailing_list.uuid
        })
    else:
        unsubscribe_absolute_url = '#'
    context = get_test_email_context(unsub=unsubscribe_absolute_url)
    connection = email.campaign.mailing_list.get_email_connection() if email.campaign.mailing_list else None
    try:
        return send_campaign_email(email, context, recipient_list, connection, is_test=True)
    except (SMTPException, OSError):
        logger.exception('Could not send a test of "%s".' % email.uuid)
        return False


def send_campaign(campaign):
    campaign.status = CampaignStatus.DELIVERING
    campaign.save(update_fields=['status'])
    # Every start has its own date. If the date changes, somebody sent the
    # campaign on while this worker hung, and another worker has it now.
    this_start = type(campaign).objects.filter(
        pk=campaign.pk, status=CampaignStatus.DELIVERING, send_date=campaign.send_date
    )
    site = get_current_site(request=None)  # get site based on SITE_ID

    if campaign.track_clicks:
        campaign.email.enable_click_tracking()

    if campaign.track_opens:
        campaign.email.enable_open_tracking()

    try:
        with campaign.mailing_list.get_email_connection() as connection:
            for subscriber in campaign.get_recipients():
                if not this_start.exists():
                    logger.warning('Campaign "%s" was taken over by another worker.' % campaign.pk)
                    return
                if not subscriber.activities.filter(activity_type=ActivityTypes.SENT, email=campaign.email).exists():
                    sent = send_campaign_email_subscriber(campaign.email, subscriber, site, connection)
                    if sent:
                        subscriber.create_activity(ActivityTypes.SENT, email=campaign.email)
                        subscriber.update_open_and_click_rate()
                        subscriber.last_sent = timezone.now()
                        subscriber.save(update_fields=['last_sent'])
    except (SMTPException, OSError):
        # The mail server is gone. Whoever has the email is in the activities,
        # so sending the campaign again goes on from here.
        logger.exception('Campaign "%s" was paused, the mail server can\'t be reached.' % campaign.pk)
        campaign.status = CampaignStatus.PAUSED
    else:
        campaign.status = CampaignStatus.SENT

    campaign.mailing_list.update_open_and_click_rate()
    this_start.update(status=campaign.status)
