"""Use Colossus like a person would, and write down everything it answers.

Opens every page, fills in and sends the forms it finds on them, reads the
mail that goes out and dumps the tables. Two versions of the app started
from the same data should write the same file.

compare.sh runs it. APP_DIR, HARNESS_MEDIA and DATABASE_URL say on what.
"""
import datetime
import json
import re
import sys

from common import start

clock = start(2020, '2020-03-02 14:30:00')

from bs4 import BeautifulSoup  # noqa: E402
from django.core import mail  # noqa: E402
from django.core.files.uploadedfile import SimpleUploadedFile  # noqa: E402
from django.db import connection  # noqa: E402
from django.test import Client  # noqa: E402

from colossus.apps.campaigns.models import Campaign, Email, Link  # noqa: E402
from colossus.apps.core.models import Token  # noqa: E402
from colossus.apps.lists.models import MailingList, SubscriberImport  # noqa: E402
from colossus.apps.notifications.models import Notification  # noqa: E402
from colossus.apps.subscribers.constants import TemplateKeys  # noqa: E402
from colossus.apps.subscribers.models import Subscriber, Tag  # noqa: E402
from colossus.apps.templates.models import EmailTemplate  # noqa: E402

pages = []


def random_name(text):
    """Django adds random letters when a file name is taken."""
    return re.sub(r'(people|bad)_\w{7}\.csv', r'\1_RANDOM.csv', text)


def tables(skip=()):
    """Every row of every table, as text."""
    out = {}
    with connection.cursor() as c:
        for name in sorted(connection.introspection.table_names(c)):
            if name in skip:
                continue
            c.execute('select * from "%s"' % name)
            columns = [d[0] for d in c.description]
            rows = ([random_name(str(v)) for v in row] for row in c.fetchall())
            out[name] = {'columns': columns, 'rows': sorted(rows, key=lambda r: (len(r[0]), r))}
    return out


def record(who, label, response):
    if getattr(response, 'streaming', False):
        body = b''.join(response.streaming_content)
    else:
        body = response.content
    text = body.decode('utf-8', 'backslashreplace')
    text = random_name(text)
    text = re.sub(r'(name=.csrfmiddlewaretoken. value=.)\w+', r'\1TOKEN', text)
    pages.append({
        'who': who, 'what': label, 'status': response.status_code,
        'type': response.get('Content-Type'), 'location': response.get('Location'),
        'frame': response.get('X-Frame-Options'), 'body': text,
    })
    return text


class Crash(dict):
    status_code = 500

    def __init__(self, e):
        super().__init__()
        self.content = ('%s: %s' % (type(e).__name__, e)).encode()


class Person:
    pause = 30

    def __init__(self, name, ip, **headers):
        self.name = name
        self.client = Client(enforce_csrf_checks=True, REMOTE_ADDR=ip, HTTP_ACCEPT='text/html', **headers)

    def ask(self, method, url, *args, **headers):
        """A crash in a view reaches the test client as an exception. Take it as an answer."""
        try:
            return getattr(self.client, method)(url, *args, **headers)
        except Exception as e:
            return Crash(e)

    def get(self, url, **headers):
        return record(self.name, 'GET ' + url, self.ask('get', url, **headers))

    def fill(self, page, action=None, **values):
        """Open a page, fill in the form on it and send it, as a browser would."""
        html = self.ask('get', page).content.decode()
        forms = BeautifulSoup(html, 'html.parser').find_all('form')
        forms = [f for f in forms if (f.get('method') or '').lower() == 'post']
        if action:
            forms = [f for f in forms if (f.get('action') or '').startswith(action)]
        else:
            forms = [f for f in forms if not re.search('logout|clear-all|mark-all|revert', f.get('action') or '')]
        if not forms:
            pages.append({'who': self.name, 'what': 'FORM %s' % page, 'status': None, 'body': 'no form'})
            return None
        form, data = forms[0], {}
        for field in form.find_all(['input', 'textarea', 'select']):
            name, kind = field.get('name'), field.get('type', 'text')
            if not name or kind in ('submit', 'file', 'button'):
                continue
            if kind in ('checkbox', 'radio') and not field.has_attr('checked'):
                continue
            if field.name == 'textarea':
                # A browser drops the first newline after the tag.
                data[name] = re.sub(r'^\r?\n', '', field.text)
            elif field.name == 'select':
                chosen = [o.get('value', o.text) for o in field.find_all('option') if o.has_attr('selected')]
                if field.has_attr('multiple'):
                    data[name] = chosen
                else:
                    data[name] = chosen[0] if chosen else field.find('option').get('value', '')
            else:
                data[name] = field.get('value', 'on' if kind in ('checkbox', 'radio') else '')
        for button in form.find_all('button'):
            if button.get('name') and button['name'] not in values:
                data.setdefault(button['name'], button.get('value', ''))
        data.update(values)
        target = form.get('action') or page
        response = self.ask('post', target, data)
        shown = sorted((k, str(v)) for k, v in data.items() if k != 'csrfmiddlewaretoken' and 'password' not in k)
        record(self.name, 'POST %s %s' % (target, json.dumps(shown, ensure_ascii=False)), response)
        clock.tick(datetime.timedelta(seconds=self.pause))
        return response

    def leave(self):
        """Use whatever log-out control the page has."""
        soup = BeautifulSoup(self.ask('get', '/campaigns/').content.decode(), 'html.parser')
        link = soup.find('a', href='/accounts/logout/')
        if link:
            response = self.ask('get', link['href'])
        else:
            form = soup.find('form', action='/accounts/logout/')
            response = self.ask('post', form['action'], {
                'csrfmiddlewaretoken': form.find('input', attrs={'name': 'csrfmiddlewaretoken'})['value']})
        pages.append({'who': self.name, 'what': 'log out', 'status': response.status_code,
                      'location': response.get('Location'), 'body': ''})
        self.get('/campaigns/')


def every_page():
    yield '/'
    yield '/settings/'
    for page in ('profile', 'password-change', 'password-change/done'):
        yield '/accounts/%s/' % page
    yield '/lists/'
    yield '/lists/add/'
    for m in MailingList.objects.order_by('pk'):
        base = '/lists/%d/' % m.pk
        for page in ('', 'subscribers/', 'subscribers/?page=2', 'subscribers/?q=reader.1', 'subscribers/?tags__in=1',
                     'subscribers/add/', 'subscribers/import/', 'subscribers/import/csv/', 'subscribers/import/paste/',
                     'tags/', 'tags/?q=vip', 'tags/add/', 'tags/bulk-tag/', 'forms/', 'forms/editor/',
                     'forms/editor/design/', 'settings/', 'settings/subscription/', 'settings/defaults/',
                     'settings/smtp/', 'charts/subscriptions/', 'charts/domains/', 'charts/locations/',
                     'locations/US/', 'locations/BR/'):
            yield base + page
        for key in sorted(TemplateKeys.LABELS):
            yield '%sforms/editor/%s/' % (base, key)
            yield '%sforms/editor/%s/preview/' % (base, key)
        for s in list(m.subscribers.order_by('pk')[:8]) + list(m.subscribers.order_by('-click_rate', 'pk')[:4]):
            for page in ('', 'edit/', 'delete/'):
                yield '%ssubscribers/%d/%s' % (base, s.pk, page)
        for t in Tag.objects.filter(mailing_list=m).order_by('pk'):
            yield '%stags/%d/edit/' % (base, t.pk)
            yield '%stags/%d/delete/' % (base, t.pk)
        for i in SubscriberImport.objects.filter(mailing_list=m).order_by('pk'):
            for page in ('', 'queued/', 'download/', 'delete/'):
                yield '%ssubscribers/import/csv/%d/%s' % (base, i.pk, page)
    yield '/campaigns/'
    for q in ('status=1', 'status=2', 'status=3', 'status=x', 'q=issue+1', 'page=2'):
        yield '/campaigns/?' + q
    yield '/campaigns/add/'
    yield '/campaigns/add/?mailing_list=1&tag=1'
    yield '/campaigns/ajax/load-list-tags/?id=1'
    for c in Campaign.objects.order_by('pk'):
        for page in ('', 'scheduled/', 'preview/', 'reports/', 'reports/locations/', 'reports/locations/US/', 'links/',
                     'edit/', 'edit/name/', 'edit/recipients/', 'edit/from/', 'edit/subject/', 'edit/content/',
                     'edit/content/template/', 'edit/test-email/', 'preview-email/', 'send/', 'send/done/', 'delete/',
                     'schedule/'):
            yield '/campaigns/%d/%s' % (c.pk, page)
    for link in Link.objects.filter(email__isnull=False).order_by('pk')[:6]:
        yield '/campaigns/%d/links/%d/edit/' % (link.email.campaign_id, link.pk)
    yield '/templates/'
    yield '/templates/?q=fancy'
    yield '/templates/add/'
    for t in EmailTemplate.objects.order_by('pk'):
        for page in ('', 'edit/', 'preview/', 'delete/'):
            yield '/templates/%d/%s' % (t.pk, page)
    yield '/notifications/'
    yield '/notifications/unread/'
    for n in Notification.objects.order_by('pk'):
        yield '/notifications/%d/' % n.pk
    yield '/no-such-page/'


def crawl(person):
    for url in list(every_page()):
        person.get(url)
        clock.tick(datetime.timedelta(seconds=1))


skip = {'django_session', 'django_migrations'}
report = {'before': tables(skip)}

# People who are not logged in.
visitor = Person('visitor', '200.160.2.3')
weekly, product = MailingList.objects.get(slug='weekly'), MailingList.objects.get(slug='product')
for url in ('/', '/campaigns/', '/setup/', '/setup/account/', '/weekly/', '/weekly/unsubscribe/', '/nothing/',
            '/accounts/login/', '/accounts/password-reset/', '/subscribe/%s/' % weekly.uuid,
            '/subscribe/%s/confirm/' % weekly.uuid, '/subscribe/%s/confirm/nonsense/' % weekly.uuid,
            '/unsubscribe/%s/' % weekly.uuid, '/goodbye/%s/' % weekly.uuid):
    visitor.get(url)

# The same passwords as before.
ana, li = Person('ana', '193.0.6.139'), Person('li', '1.1.1.1')
ana.fill('/accounts/login/', username='ana', password='wrong')
ana.fill('/accounts/login/', username='ana', password='correct horse 1')
li.fill('/accounts/login/', username='li', password='correct horse 2')

crawl(ana)
for url in ('/', '/accounts/profile/', '/lists/1/subscribers/3/', '/campaigns/14/', '/campaigns/14/scheduled/',
            '/campaigns/1/reports/'):
    li.get(url)

# A new list, and people joining it by the public form.
ana.fill('/lists/add/', name='Garden & home', slug='garden', campaign_default_from_name='Garden',
         campaign_default_from_email='garden@example.com', website_url='https://example.com/garden')
garden = MailingList.objects.get(slug='garden')
g = '/lists/%d/' % garden.pk
for i in range(6):
    guest = Person('guest %d' % i, '133.11.0.%d' % (i + 1))
    guest.fill('/subscribe/%s/' % garden.uuid, email='Guest%d@example.org' % i)
    token = Token.objects.order_by('-pk').first()
    if token and i != 5:
        guest.get('/subscribe/%s/confirm/%s/' % (garden.uuid, token.text))
guest.fill('/subscribe/%s/' % garden.uuid, email='Guest0@example.org')
guest.fill('/subscribe/%s/' % garden.uuid, email='not an address')
guest.fill('/unsubscribe/%s/' % garden.uuid, email='Guest1@example.org')
guest.fill('/unsubscribe/%s/' % garden.uuid, email='nobody@example.org')

# Someone who hammers the public forms. Ten and five tries are allowed.
bot = Person('bot', '203.0.113.50')
bot.pause = 1
for i in range(12):
    bot.fill('/subscribe/%s/' % garden.uuid, email='bot%d@example.org' % i)
for i in range(7):
    bot.fill('/unsubscribe/%s/' % garden.uuid, email='bot%d@example.org' % i)

# Everyday work.
ana.fill(g + 'subscribers/add/', email='New.Person@Example.ORG', name='New Person')
ana.fill(g + 'subscribers/add/', email='New.Person@example.org', name='Twice')
new = Subscriber.objects.get(name='New Person')
ana.fill('%ssubscribers/%d/edit/' % (g, new.pk), name='Renamed Person', email='renamed@example.net',
         optin_date='2020-02-29 23:15:00', status='2')
ana.fill(g + 'subscribers/import/paste/', status='2',
         emails='a1@example.org, a2@example.org\nA1@example.org\na3@example.com')
ana.fill(g + 'subscribers/import/paste/', emails='broken', status='2')
ana.fill(g + 'tags/add/', name='keen', description='Keen gardeners')
keen = Tag.objects.get(name='keen')
ana.fill(g + 'tags/bulk-tag/', tag=str(keen.pk), emails='a1@example.org\na2@example.org\nmissing@example.org')
ana.fill('%stags/%d/edit/' % (g, keen.pk), name='very-keen', description='')
csv = ('mail,who,when\nb1@example.org,Bo,2020-01-05 10:00:00\nb2@example.org,Bea,2020-01-06 11:00:00\n'
       'a1@example.org,Al,2020-01-07 12:00:00\n')
ana.fill(g + 'subscribers/import/csv/', file=SimpleUploadedFile('people.csv', csv.encode(), 'text/csv'))
imported = SubscriberImport.objects.order_by('-pk').first()
i = '%ssubscribers/import/csv/%d/' % (g, imported.pk)
ana.fill(i, __column_0='', __column_1='name', __column_2='optin_date', submit='save')
ana.fill(i, __column_0='email', __column_1='name', __column_2='optin_date', subscriber_status='2', strategy='3',
         submit='import')
ana.get(i + 'download/')
bad = 'mail,who\nno-at-sign,Bo\n'
ana.fill(g + 'subscribers/import/csv/', file=SimpleUploadedFile('bad.csv', bad.encode(), 'text/csv'))
broken = SubscriberImport.objects.order_by('-pk').first()
ana.fill('%ssubscribers/import/csv/%d/' % (g, broken.pk), __column_0='email', __column_1='name', submit='import')
ana.fill('%ssubscribers/import/csv/%d/delete/' % (g, broken.pk))
ana.fill(g + 'settings/', name='Garden', slug='garden', contact_email_address='hi@example.com')
ana.fill(g + 'settings/subscription/', list_manager='garden-manager@example.com')
ana.fill(g + 'settings/defaults/', campaign_default_email_subject='From the garden')
ana.fill(g + 'forms/editor/design/', forms_custom_css='body { color: green }', forms_custom_header='<b>Garden</b>')
ana.fill(g + 'forms/editor/welcome-email/', subject='Welcome!', send_email='on', from_email='garden@example.com')
ana.fill(g + 'forms/editor/subscribe/', content_html='<p>Join us</p>')
ana.fill('/templates/add/', name='Garden template')
template = EmailTemplate.objects.get(name='Garden template')
ana.fill('/templates/%d/edit/' % template.pk, name='Garden template 2')

# A campaign from start to finish.
ana.fill('/campaigns/add/', name='Spring')
spring = Campaign.objects.get(name='Spring')
c = '/campaigns/%d/' % spring.pk
ana.fill(c + 'edit/recipients/', mailing_list=str(garden.pk), tag='')
ana.fill(c + 'edit/from/', from_name='Garden', from_email='garden@example.com')
ana.fill(c + 'edit/subject/', subject='Spring is here', preview='Seeds')
ana.fill(c + 'edit/content/template/', template=str(template.pk))
ana.fill(c + 'edit/content/', content='<p>Hi {{ name }}</p><a href="https://example.com/seeds?a=1&b=2">Seeds</a>')
ana.fill(c + 'edit/test-email/', email='check@example.com')
ana.get(c + 'edit/')
ana.fill(c + 'schedule/', send_date='2020-03-01 09:00')
ana.fill(c + 'schedule/', send_date='2020-07-01 09:00')
ana.get(c + 'scheduled/')
ana.fill(c + 'scheduled/', action=c + 'revert-draft/')
ana.get(c + 'replicate/')
ana.fill(c + 'send/')
email = Email.objects.get(campaign=spring)
readers = list(garden.subscribers.filter(status=2).order_by('pk'))
for n, reader in enumerate(readers):
    someone = Person('reader %d' % n, '129.132.0.%d' % (n + 1))
    someone.get('/track/open/%s/%s/' % (email.uuid, reader.uuid))
    if n % 2:
        for link in Link.objects.filter(email=email).order_by('pk'):
            someone.get('/track/click/%s/%s/' % (link.uuid, reader.uuid))
someone.get('/unsubscribe/%s/%s/%s/' % (garden.uuid, reader.uuid, spring.uuid))
for n in range(7):  # more than the rate limit allows
    someone.get('/unsubscribe/%s/%s/%s/' % (garden.uuid, reader.uuid, spring.uuid))
some_link = Link.objects.filter(email__campaign_id=1).order_by('pk').first()
ana.fill('/campaigns/1/links/%d/edit/' % some_link.pk, url='https://example.com/changed')
ana.fill('/campaigns/2/delete/')
ana.fill('%ssubscribers/%d/delete/' % (g, readers[0].pk))
ana.fill('%stags/%d/delete/' % (g, keen.pk))

# Account and site.
ana.fill('/settings/', name='Colossus 2', domain='mail.example.com')
ana.fill('/accounts/profile/', first_name='Ana Lúcia', last_name='Silva', timezone='Asia/Tokyo')
ana.fill('/accounts/password-change/', old_password='correct horse 1',
         new_password1='battery staple 9', new_password2='battery staple 9')
li.fill('/accounts/profile/', timezone='')
crawl(ana)
li.get('/lists/1/subscribers/3/')

# The bell menu sends these with JavaScript.
for url in ('/notifications/mark-all-as-read/', '/notifications/clear-all/'):
    record('ana', 'AJAX ' + url, ana.ask('post', url, HTTP_X_REQUESTED_WITH='XMLHttpRequest'))
record('li', 'POST clear', li.ask('post', '/notifications/clear-all/'))
ana.leave()
ana.fill('/accounts/login/', username='ana', password='battery staple 9')
visitor.fill('/accounts/password-reset/', email='sam@example.com')
reset = re.search(r'/accounts/reset/\S+', mail.outbox[-1].body)
if reset:
    first = visitor.ask('get', reset.group())
    pages.append({'who': 'visitor', 'what': 'reset link', 'status': first.status_code, 'body': ''})
    visitor.fill(first.get('Location'), new_password1='tower bridge 7', new_password2='tower bridge 7')
    visitor.fill('/accounts/login/', username='sam', password='tower bridge 7')

report['after'] = tables(skip)
# Salts are random. Keep the kind of hash only.
users = report['after']['auth_user']
for row in users['rows']:
    n = users['columns'].index('password')
    row[n] = row[n].split('$')[0]
report['pages'] = pages
report['mail'] = [{
    'subject': m.subject, 'body': re.sub(r'/reset/\S+', '/reset/LINK', m.body), 'from': m.from_email, 'to': m.to,
    'headers': {k: str(v) for k, v in m.extra_headers.items()},
    'alternatives': [[str(part) for part in a] for a in getattr(m, 'alternatives', [])],
} for m in mail.outbox]
with open(sys.argv[1], 'w', encoding='utf-8') as fh:
    json.dump(report, fh, ensure_ascii=False)
statuses = {}
for p in pages:
    statuses[p['status']] = statuses.get(p['status'], 0) + 1
print(len(pages), 'answers', statuses, len(mail.outbox), 'messages')
for p in pages:
    if p['status'] is None or p['status'] >= 500:
        print('  ', p['status'], p['who'], p['what'][:120], '|', p['body'][:120])
