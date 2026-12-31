"""Fill an empty Colossus database by using the app the way people do.

compare.sh runs it, on the old version.
"""
import csv
import datetime
import io
import json
import random

from common import start

clock = start(1122, '2020-01-06 09:00:00')
rnd = random.Random(1122)

from django.contrib.sites.models import Site  # noqa: E402
from django.core import mail  # noqa: E402
from django.core.files.base import ContentFile  # noqa: E402
from django.test import Client  # noqa: E402

from colossus.apps.accounts.models import User  # noqa: E402
from colossus.apps.campaigns.models import Campaign, Link  # noqa: E402
from colossus.apps.lists.models import MailingList, SubscriberImport  # noqa: E402
from colossus.apps.lists.tasks import import_subscribers  # noqa: E402
from colossus.apps.subscribers.constants import ActivityTypes, Status  # noqa: E402
from colossus.apps.subscribers.models import Domain, Subscriber, Tag  # noqa: E402
from colossus.apps.templates.models import EmailTemplate  # noqa: E402

Site.objects.update_or_create(pk=1, defaults={'name': 'Colossus', 'domain': 'mail.example.com'})
# Test-only accounts in a throwaway database.
people = [
    User.objects.create_superuser('ana', 'ana@example.com', 'correct horse 1', timezone='America/Sao_Paulo'),
    User.objects.create_user('li', 'li@example.com', 'correct horse 2', timezone='Asia/Kathmandu', first_name='李'),
    User.objects.create_user('sam', 'sam@example.com', 'correct horse 3'),
]
FIRST = 'Ana José Zoë 李 Олег Fatima Jürgen Siân Noor Emmanuel Þór Mia'.split()
LAST = "O'Brien Müller García 王 Иванов Khan Ødegård Smith-Jones da-Silva Kaya".split()
HOSTS = 'example.com example.org mail.example.net Example.COM'.split()
# Public addresses of well-known DNS servers and universities, for the country lookup.
IPS = ['8.8.8.8', '1.1.1.1', '193.0.6.139', '200.160.2.3', '133.11.0.1', '129.132.0.1', '41.0.0.1',
       '2001:4860:4860::8888', '127.0.0.1', '203.0.113.9']

lists = []
for name, slug in (('Weekly news', 'weekly'), ('Product café ☕', 'product'), ('Old list', 'old'), ('Empty', 'empty')):
    lists.append(MailingList.objects.create(
        name=name, slug=slug, campaign_default_from_name='News desk', campaign_default_from_email='news@example.com',
        campaign_default_email_subject='Hello & <welcome>', website_url='https://example.com',
        list_manager='list@example.com' if slug == 'weekly' else ''))
    clock.tick(datetime.timedelta(minutes=7))
tags = [Tag.objects.create(name=n, description='The %s ones' % n, mailing_list=mailing_list)
        for mailing_list in lists[:3] for n in ('vip', 'trial', 'staff')]

n = 0
for mailing_list, count in zip(lists, (420, 160, 60, 0)):
    for _ in range(count):
        n += 1
        clock.tick(datetime.timedelta(minutes=rnd.randint(1, 90)))
        statuses = (Status.SUBSCRIBED, Status.PENDING, Status.UNSUBSCRIBED, Status.CLEANED)
        status = rnd.choices(statuses, (80, 8, 9, 3))[0]
        host = rnd.choice(HOSTS)
        subscriber = Subscriber.objects.create_subscriber(
            'Reader.%d@%s' % (n, host), mailing_list=mailing_list,
            domain=Domain.objects.get_or_create(name='@' + host)[0],
            name=rnd.choice(['', '%s %s' % (rnd.choice(FIRST), rnd.choice(LAST))]),
            status=status, optin_ip_address=rnd.choice(IPS))
        subscriber.create_activity(ActivityTypes.SUBSCRIBED, ip_address=subscriber.optin_ip_address)
        if status == Status.UNSUBSCRIBED:
            subscriber.create_activity(ActivityTypes.UNSUBSCRIBED, ip_address=rnd.choice(IPS))
        for tag in tags:
            if tag.mailing_list_id == mailing_list.pk and rnd.random() < .25:
                subscriber.tags.add(tag)
    mailing_list.update_subscribers_count()

for m, rows in ((lists[0], 40), (lists[1], 25)):
    out = io.StringIO()
    writer = csv.writer(out)
    writer.writerow(['email', 'name', 'opt in', 'confirmed'])
    for i in range(rows):
        writer.writerow(['import%d@example.org' % i, ' %s   %s ' % (rnd.choice(FIRST), rnd.choice(LAST)),
                         '2019-03-31 01:30:00', '2019-10-27 02:30:00'])
    subscriber_import = SubscriberImport.objects.create(
        mailing_list=m, user=people[0], file=ContentFile(out.getvalue().encode(), name='people.csv'), size=rows,
        subscriber_status=Status.SUBSCRIBED, strategy=3, status=2,
        columns_mapping=json.dumps({0: 'email', 1: 'name', 2: 'optin_date', 3: 'confirm_date'}))
    print(import_subscribers(subscriber_import.pk))
    clock.tick(datetime.timedelta(hours=3))

plain = EmailTemplate.objects.create(name='Plain')
fancy = EmailTemplate.objects.create(name='Fancy ✨', content=plain.content.replace(
    '{% block content %}{% endblock %}',
    '{% block header %}<h1><a href="https://example.com/home?a=1&b=2">Home</a></h1>{% endblock %}\n'
    '{% block content %}<p>Write here</p>{% endblock %}'))

client = Client()
for i in range(14):
    mailing_list = lists[i % 3]
    campaign = Campaign.objects.create(
        name='Issue %d' % (i + 1), mailing_list=mailing_list,
        tag=tags[(i % 3) * 3] if i % 4 == 1 else None)
    email = campaign.email
    email.template = fancy if i % 2 else plain
    email.set_template_content()
    email.set_blocks()
    blocks = email.get_blocks()
    blocks['content'] = ('<p>Hello {{ name }}, issue %d. Price: 5 €.</p><a href="https://example.com/%d">Read</a> '
                         '<a href=\'https://example.org/x?q=é&n=%d\'>More</a>' % (i + 1, i, i))
    email.set_blocks(blocks)
    email.from_email, email.from_name = 'news@example.com', 'News "desk"'
    email.subject, email.preview = 'Issue %d — news & more' % (i + 1), 'In this issue'
    email.save()
    clock.tick(datetime.timedelta(hours=5))
    if i >= 11:
        continue  # stays a draft
    campaign.send()
    campaign.refresh_from_db()
    reached = list(campaign.get_recipients().order_by('pk'))
    links = list(Link.objects.filter(email=email).order_by('pk'))
    for subscriber in reached:
        clock.tick(datetime.timedelta(seconds=rnd.randint(5, 200)))
        if rnd.random() < .35:
            subscriber.open(email, rnd.choice([None, rnd.choice(IPS)]))
        if rnd.random() < .12:
            subscriber.click(rnd.choice(links), rnd.choice(IPS))
        if rnd.random() < .01:
            r = client.get('/unsubscribe/%s/%s/%s/' % (mailing_list.uuid, subscriber.uuid, campaign.uuid),
                           REMOTE_ADDR='198.51.100.%d' % rnd.randint(1, 250))
            assert r.status_code == 302, r.status_code
Campaign.objects.filter(name='Issue 14').update(
    status=2, send_date=datetime.datetime(2020, 9, 1, 12, 0, tzinfo=datetime.timezone.utc))
print('messages sent:', len(mail.outbox), 'subscribers:', Subscriber.objects.count(), 'now:', datetime.datetime.now())
