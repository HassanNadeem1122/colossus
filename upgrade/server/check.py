"""
Use Colossus on the machine that setup.sh made, the way its owner and readers
would, and break the services while it sends. Run it as root.

    python3 upgrade/server/check.py
"""
import csv
import email
import email.policy
import io
import os
import re
import socket
import subprocess
import sys
import time
from collections import Counter
from pathlib import Path

import requests

SITE = 'https://colossus.test'
PEOPLE = 1000
MAILBOX = Path('/home/inbox/Maildir/new')
failures = []


def check(what, got, expected):
    ok = got == expected
    wanted = '' if ok else ', expected %s' % (expected,)
    print('%s  %s: %s%s' % ('ok  ' if ok else 'FAIL', what, got, wanted), flush=True)
    if not ok:
        failures.append(what)


def run(*command):
    return subprocess.run(command, check=True, capture_output=True, text=True).stdout.strip()


def sql(query):
    return run('su', 'postgres', '-c', 'psql -At colossus -c "%s"' % query)


def wait(what, condition, seconds=240):
    end = time.time() + seconds
    while time.time() < end:
        value = condition()
        if value:
            return value
        time.sleep(0.2)
    print(run('tail', '-n', '40', '/home/colossus/logs/celery_worker.log'))
    sys.exit('gave up waiting: %s' % what)


def listening(port):
    try:
        socket.create_connection(('127.0.0.1', port), timeout=5).close()
    except OSError:
        return False
    return True


def visitor():
    session = requests.Session()
    session.verify = '/etc/ssl/certs/ca-certificates.crt'
    return session


owner = visitor()


def submit(path, data=None, files=None, session=owner, **kwargs):
    page = session.get(SITE + path)
    page.raise_for_status()
    token = re.search(r'name="csrfmiddlewaretoken" value="(\w+)"', page.text)[1]
    answer = session.post(
        SITE + path, {'csrfmiddlewaretoken': token, **(data or {})}, files=files,
        headers={'Referer': SITE + path}, **kwargs
    )
    answer.raise_for_status()
    if 'invalid-feedback' in answer.text:
        sys.exit('%s: %s' % (path, re.findall(r'invalid-feedback.*?<', answer.text, re.S)))
    return answer


def inbox(subject):
    """Who got it, and the messages."""
    messages = {}
    people = Counter()
    for path in MAILBOX.glob('*') if MAILBOX.exists() else ():
        message = email.message_from_bytes(path.read_bytes(), policy=email.policy.default)
        if message['Subject'] == subject:
            people[message['X-Original-To']] += 1
            messages[message['X-Original-To']] = message
    return people, messages


def delivered(subject, count):
    return wait('%s mails "%s"' % (count, subject), lambda: sum(inbox(subject)[0].values()) >= count)


def sent(campaign):
    query = 'select count(*) from colossus_activities a join colossus_emails e on e.id = a.email_id ' \
            'where a.activity_type = %s and e.campaign_id = %s'
    return int(sql(query % (SENT, campaign)))


def new_campaign(subject):
    page = submit('/campaigns/add/', {'name': subject})
    number = re.search(r'/campaigns/(\d+)/', page.url)[1]
    submit('/campaigns/%s/edit/recipients/' % number, {'mailing_list': 1})
    submit('/campaigns/%s/edit/from/' % number, {'from_name': 'Acme, Inc.', 'from_email': 'news@example.test'})
    submit('/campaigns/%s/edit/subject/' % number, {'subject': subject})
    submit('/campaigns/%s/edit/content/template/' % number, {'template': ''})
    submit('/campaigns/%s/edit/content/' % number, {
        'content': '<p>Hello {{ name }}</p><a href="%s/accounts/login/?a=1&amp;b=2">Look</a>' % SITE,
        'footer': '<a href="{{ unsub }}">Unsubscribe</a>',
        'action': 'save_and_close',
    })
    return number


def status(campaign):
    return int(sql('select status from colossus_campaigns where id = %s' % campaign))


# See ActivityTypes and CampaignStatus.
SENT = 3
STATUS_SENT, STATUS_DELIVERING, STATUS_PAUSED = 1, 5, 6

print('RabbitMQ', run('rabbitmqctl', 'version').splitlines()[-1])
print('PostgreSQL', sql('show server_version'))
print(subprocess.run(['nginx', '-v'], capture_output=True, text=True).stderr.strip())
print(run('postconf', 'mail_version'), '\n')

# The web server
answer = visitor().get('http://colossus.test/accounts/login/', allow_redirects=False)
check('http goes to https', (answer.status_code, answer.headers.get('Location')), (301, SITE + '/accounts/login/'))
answer = visitor().get(SITE + '/accounts/login/')
check('HSTS, frames, cookies', (
    'max-age' in answer.headers.get('Strict-Transport-Security', ''), answer.headers.get('X-Frame-Options'),
    all(cookie.secure for cookie in answer.cookies),
), (True, 'SAMEORIGIN', True))
files = re.findall(r'(?:href|src)="(/static/[^"]+)"', answer.text)
check('style sheets and scripts load', {visitor().get(SITE + path).status_code for path in files}, {200})

# The owner sets it up, and imports a list from Excel
password = os.urandom(12).hex()
owner.get(SITE + '/setup/')
submit('/setup/account/', {
    'username': 'owner', 'email': 'owner@example.test', 'password1': password, 'password2': password
})
submit('/lists/add/', {
    'name': 'Zoë’s news', 'slug': 'news', 'campaign_default_from_name': 'Acme, Inc.',
    'campaign_default_from_email': 'news@example.test', 'website_url': 'https://example.test'
})
people = ['p%d@example.test' % number for number in range(PEOPLE)]
text = io.StringIO()
writer = csv.writer(text, delimiter=';')
writer.writerow(['email', 'name'])
writer.writerows([person, 'Müller, %d' % number] for number, person in enumerate(people))
page = submit('/lists/1/subscribers/import/csv/', files={'file': ('people.csv', text.getvalue().encode('cp1252'))})
submit(page.url[len(SITE):], {
    '__column_0': 'email', '__column_1': 'name', 'subscriber_status': 2, 'strategy': 3, 'submit': 'import'
})
wait('the import', lambda: sql('select status from colossus_subscribers_imports') == '4')
check('imported through RabbitMQ', int(sql('select count(*) from colossus_subscribers where status = 2')), PEOPLE)

# The mail server restarts while a campaign goes out
first = new_campaign('First')
send = '/campaigns/%s/send/' % first
page = owner.get(SITE + send).text
token = re.search(r'name="csrfmiddlewaretoken" value="(\w+)"', page)[1]
for click in range(2):
    owner.post(SITE + send, {'csrfmiddlewaretoken': token}, headers={'Referer': SITE + send}).raise_for_status()
wait('the campaign to start', lambda: sent(first) > 100)
run('systemctl', 'restart', 'postfix')
at_restart = sent(first)
wait('the campaign to end', lambda: status(first) in (STATUS_SENT, STATUS_PAUSED))
print('      Postfix restarted after %d of %d' % (at_restart, PEOPLE))
if status(first) == STATUS_PAUSED:
    # systemctl comes back before Postfix listens. Sent on too early, it would only pause again.
    wait('Postfix to come back', lambda: listening(25))
    print('      paused, and sent on')
    submit(send)
    wait('the rest', lambda: status(first) == STATUS_SENT)
delivered('First', PEOPLE)
time.sleep(3)
got, messages = inbox('First')
check('two clicks on Send and a restart, people who got it', len(got), PEOPLE)
check('people who got it twice', sum(count > 1 for count in got.values()), 0)

# A reader
message = messages['p7@example.test']
check('sender and reader', (message['From'], message['To']), (
    '"Acme, Inc." <news@example.test>', '"Müller, 7" <p7@example.test>'
))
html = message.get_body(('html',)).get_content()
link = re.search(r'href="([^"]+/track/click/[^"]+)"', html)[1]
answer = visitor().get(link, allow_redirects=False)
if answer.status_code == 301:
    answer = visitor().get(answer.headers.get('Location'), allow_redirects=False)
check('a link with two parameters', answer.headers.get('Location'), SITE + '/accounts/login/?a=1&b=2')
pixel = visitor().get(re.search(r'src="([^"]+/track/open/[^"]+)"', html)[1])
check('the open pixel', (pixel.status_code, pixel.headers['Content-Type']), (200, 'image/png'))
clicks = 'select unique_clicks_count from colossus_campaigns where id = %s' % first
check('the click is counted by the worker', wait('the click', lambda: int(sql(clicks))), 1)

# The unsubscribe button in Gmail
for number in range(20, 32):
    header = messages['p%d@example.test' % number]['List-Unsubscribe']
    address = re.search(r'<(https://[^>]+)>', header)[1]
    answer = visitor().post(address, {'List-Unsubscribe': 'One-Click'}, allow_redirects=False)
    if answer.status_code != 200:
        break
gone = int(sql('select count(*) from colossus_subscribers where status = 3'))
check('unsubscribe button, twelve people from one mail service', (answer.status_code, gone), (200, 12))
mailing_list = address.split('/')[4]
submit('/unsubscribe/%s/' % mailing_list, {'email': 'P40@example.test'}, session=visitor())
gone = sql("select status from colossus_subscribers where email = 'p40@example.test'")
check('unsubscribe form, other capitals', gone, '3')

# A visitor who invents a new IP address every time. Each of the three web
# processes counts for itself, so the limit of ten is thirty at most.
stranger = visitor()
page = SITE + '/subscribe/%s/' % mailing_list
let_in = 0
for number in range(60):
    answer = stranger.post(page, {'email': 'x%d@example.test' % number},
                           headers={'X-Forwarded-For': '9.9.9.%d' % number})
    let_in += 'Too many requests' not in answer.text
check('sixty sign-ups from one address, at most thirty let in', 10 <= let_in <= 30, True)
print('      %d let in' % let_in)
delivered('Please Confirm Subscription', let_in)

# The worker is killed while a campaign goes out
left = int(sql('select count(*) from colossus_subscribers where status = 2'))
second = new_campaign('Second')
submit('/campaigns/%s/send/' % second)
wait('the campaign to start', lambda: sent(second) > 100)
subprocess.run(['pkill', '-9', '-f', 'celery -A colossus worker'], check=True)
at_kill = sent(second)
print('      worker killed after %d of %d' % (at_kill, left))
wait('supervisor to start it again', lambda: 'RUNNING' in run('supervisorctl', 'status', 'colossus_celery_worker'))
time.sleep(5)
check('nothing is sent while nobody looks', (status(second), sent(second)), (STATUS_DELIVERING, at_kill))
# Ten minutes go by
sql("update colossus_campaigns set send_date = send_date - interval '11 min', "
    "create_date = create_date - interval '11 min' where id = %s" % second)
sql("update colossus_activities set date = date - interval '11 min' where activity_type = %s" % SENT)
page = owner.get(SITE + '/campaigns/%s/' % second).text
check('the page says so', 'Sending stopped after %d of %d subscribers.' % (at_kill, left) in page, True)
submit('/campaigns/%s/send/' % second)
wait('the rest', lambda: status(second) == STATUS_SENT)
delivered('Second', left)
time.sleep(3)
got = inbox('Second')[0]
check('sent on, people who got it', len(got), left)
twice = sum(count > 1 for count in got.values())
check('at most the one in the air got it twice', twice <= 1, True)

# RabbitMQ restarts, then a campaign on a timer
run('systemctl', 'restart', 'rabbitmq-server')
third = new_campaign('Third')
soon = sql("select to_char(now() at time zone 'utc' + interval '70 s', 'YYYY-MM-DD HH24:MI:SS')")
submit('/campaigns/%s/schedule/' % third, {'send_date': soon})
started = time.time()
delivered('Third', left)
check('RabbitMQ restarted, the scheduled campaign went out on its own', status(third), STATUS_SENT)
check('not before its time', time.time() - started > 60, True)

errors = [line for line in Path('/home/colossus/logs/celery_worker.log').read_text().splitlines()
          if re.search(r'\bERROR\b', line)]
print('\nErrors in the worker log: %d' % len(errors))
for line in errors[:10]:
    print('   ', line[:300])
if failures:
    sys.exit('\nFailed: %s' % ', '.join(failures))
print('\nEverything as expected.')
