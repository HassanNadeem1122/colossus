# From Django 2.1 to 5.2

[Colossus](https://github.com/vitorfs/colossus) is a self-hosted app for email newsletters, written by Vitor Freitas. It ran on Django 2.1.5 and Python 3.6. Django 2.1 stopped getting security fixes in December 2019 and Python 3.6 in December 2021. This fork runs on Django 5.2.20 and Python 3.12, and every other package is at the version that was newest on 31 December 2026.

| | Before | After |
|---|---|---|
| Django | 2.1.5 | 5.2.20 |
| Python | 3.6 | 3.12 |
| Published security problems in Django, from pip-audit | 32 | 0 |
| The app's tests | 207 pass | 275 pass |

It went in steps: 2.1 to 2.2, then 3.2, then 4.2, then 5.2. Each step is one commit, and all 207 tests passed at each one before the next began. Two of them count the hidden fields on a page and got a new number at the last step, because the log-out button adds one.

## What the tests didn't notice

The app's 207 tests are good ones. But if you only follow them, you can reach Django 5.2 with every test passing and these six things broken. That was tried, by taking the fixes out again and running the old tests.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="upgrade/hidden-dark.svg">
  <img alt="All 207 of the app's old tests passed on Django 5.2 while 6 things were broken for its users." src="upgrade/hidden-light.svg" width="840">
</picture>

| What breaks | Why |
|---|---|
| No campaign goes out if the sender's name has a comma, like "Acme, Inc.". One subscriber called "Smith, John" stops it for everyone after that | Django now refuses an address where the name needs quotes, and the app never added them |
| Email previews are blank | They are frames, and Django 3.0 started to forbid frames |
| Nobody can log out | The menu has a link, and Django 5.0 wants a button |
| Times are wrong. 9:00 in São Paulo is saved as 12:06 UTC, not 12:00 | Django 5.0 no longer understands the old time zone package, `pytz` |
| The sign-up page answers "403 Forbidden" after ten tries, not a message | django-ratelimit 4 has a new default |
| Deploying to Heroku fails | Django 4.0 checks more links inside style sheets |

Each one now has a test in [test_upgrade.py](colossus/apps/core/tests/test_upgrade.py).

## How it was compared

Tests check what somebody thought of. So the two versions were also used side by side, and everything they did was compared.

A script filled a PostgreSQL database by using the old version. It made 705 subscribers and 14 campaigns, and sent 1,817 emails. Both versions then started from a copy of that database. A second script used each one the way people do. It went through the pages, filled in the forms, joined and left lists, imported files, sent a campaign, reset a password and logged out.

| Compared | Result |
|---|---|
| 5,052 rows in 25 tables after all that | 0 differences |
| 1,486 answers from the server | the same status for every one |
| 30 emails, kept in memory | the same, apart from one broken line that the new version fixes |
| Text, links and forms on the pages | the same on 1,335 of 1,486 |

The other 151 pages differ in ways that come from Django itself. Some fields now have a length limit in the HTML. "6 months from now" reads "5 months, 4 weeks from now". The password rules have curly quotes and one more line of help. The log-out link is a button, and the comparison treats the two as the same thing.

This compared the commit just before the old bugs were fixed (`49a3ac4`), so nothing else had changed yet. Two small changes were made to the old version first, because without them its own output changes from run to run or is out of date. It got a fixed order for tied rows, and current time zone data.

The time zone data matters if you still run the old version. It has the rules from 2018. Brazil dropped summer time in 2019, so the old version shows Brazilian users times that are an hour off for part of the year.

The first row of the table of broken things didn't come from this comparison. It keeps mail in memory, and Django checks the addresses in the part that talks to a mail server. A later review of the code found it. Both versions then sent mail to a small SMTP server on the same laptop, to 13 awkward names in two campaigns and a round of sign-up emails. The old version sent 36 of the 39, twelve of them to the wrong address. This one sends all 39 to the right one.

## On a real server

The app also ran on a server set up from its own files in `bin` and `etc`, with nginx, gunicorn, supervisor, PostgreSQL 16, RabbitMQ 3.12 and Postfix. The server is an Ubuntu 24.04 machine from GitHub. [Every change to this repo sets it up again](.github/workflows/server.yml) and runs these checks.

| What was done | What happened |
|---|---|
| 1,000 people imported, then two clicks on Send | One campaign went out |
| Postfix restarted while it was going out | It paused, was sent on, and all 1,000 got it once |
| The Celery worker killed in the middle of the next campaign | It stopped, the page said how far it got, and Send reached the rest |
| RabbitMQ restarted before a scheduled campaign | It went out on its own, not before its time |
| Gmail's kind of unsubscribe request for twelve people | All twelve were taken off the list |
| 60 sign-ups from one address with a made-up IP each time | The limit still stopped them |

If the worker is killed, the email in the air at that moment can arrive twice. There is no way to know whether the mail server had already taken it. The same goes for a worker that hangs for over ten minutes while somebody presses Send again. When it wakes up it sees that another one has the campaign, and stops.

It ran on a hosting service as well. The [Dockerfile](Dockerfile) went to Railway with a PostgreSQL and a RabbitMQ there, and a small test mail server that kept every email.

| What was done on Railway | What happened |
|---|---|
| Two lists of 300 people imported from a file the way Excel saves it, with accents | All 600 were there |
| One list with its own mail server and one without, two clicks on Send for each | Everyone got one email, through the right server |
| The app restarted partway, the way a new deploy does it | 182 people had the email. Ten minutes later the page offered Send again, and the other 117 got theirs. Nobody got two |
| The unsubscribe link and Gmail's button | Both worked over HTTPS |

This was done once by hand, unlike the Ubuntu run. The Docker image itself is built and started on every change.

## Old bugs that turned up

These were in the original too. Each has a test that fails on the old version.

- **A campaign could stop halfway and still say "Sent".** Mail servers close the connection after a while. With one that did so after 10 emails, 10 of 25 people got the campaign. The app now connects again. If the server stays away or refuses the new connection, the campaign is paused and its page has a button to send the rest.
- **Two clicks on Send started two jobs.** Now the second one does nothing.
- **The unsubscribe button in Gmail didn't work.** Gmail sends it as a POST and the app answered with an error. [Google asks for this](https://support.google.com/mail/answer/81126) from anyone who sends over 5,000 emails a day.
- **A list's own mail server was never used.** You could enter one in the settings of a list and the app checked it, but every email still went through the site's server. Campaigns, test emails and the welcome, confirm and goodbye emails now use it.
- Links with more than one parameter were changed on the way. `?a=1&b=2` arrived as `?a=1&amp;b=2`, so shops and partner programs could miss the second part. A migration repairs the links already saved.
- With the Heroku settings, which the Docker image uses, a wrong address crashed the app. The error pages asked for a Bootstrap folder that was gone.
- Somebody who joined as `Bob@example.com` and typed `bob@example.com` to leave got a crash.
- CSV files that Excel saves with accents in them crashed the import.
- A wrong mail server name crashed the settings page.

- **Scheduled campaigns went out at once.** The check was the wrong way round. A campaign planned for next week went out within a minute, and one whose time had passed never did.
- One CSV import broke the notifications page for the person who ran it.
- Searching the email templates always crashed.
- Adding a subscriber who was already on the list crashed. So did scheduling a campaign without a date.
- Every campaign email had a `List-ID` header that mail programs couldn't read.
- A subscriber called "Smith, John" never got any mail. It went to an address called `Smith`.
- An import that only updates people always said it had updated nobody.
- If one scheduled campaign failed, the ones after it weren't sent.
- A visitor could see times in the time zone of whoever used the site before them.

## Before you deploy it

1. Look at your campaigns. Any campaign still marked as scheduled with a date in the past will go out on the first run.
2. Look at the mail server settings of your lists. The old app saved them and never used them. This one sends through them, so an old wrong password there will stop that list.
3. Back up the database. There are five migrations. Four ran on the test data without changing a value. The fifth, `campaigns/0005`, repairs saved links that contain `&amp;`.
4. The links in campaign emails start with `https` now when you use the production settings, because those settings send every `http` request on to `https` and the unsubscribe button in Gmail doesn't follow. Set `COLOSSUS_HTTPS_ONLY=False` if you don't want that.
5. Django 5.2 needs PostgreSQL 14 or newer. Python 3.12 is required too, and Celery needs its options in a new order. The files in `bin`, `etc` and `Procfile` have it.
6. Error reports still go to `SENTRY_DSN`, now through `sentry-sdk`. Raven also sent a report for every login and logout. Those are no longer sent.
7. The browser libraries with known security problems were updated after the Python side. The look is still Bootstrap 4. If you changed the email editor yourself, it is now HugeRTE, and `tinymce` in your code becomes `hugerte`.

## What wasn't tested

- Mail went to a Postfix server on the same machine and to a test server on Railway. It never went through a real provider or Mailgun, and never to a real inbox.
- The server had a certificate it made for itself, and one worker. Railway ran the web server and the worker together in one container. Heroku wasn't tried, only the step that collects its static files.
- The largest campaign had 1,000 people. Speed wasn't measured.
- In a browser, only the login, one preview and the log-out button were checked by hand. The browser libraries came later. For those, a script opened about 50 pages and used the menus, charts, date picker and editors in the old and the new version.
- The data was made up. A real database has surprises that a script doesn't think of, so try a copy of yours first.

Two weak spots of the original are closed. `SECRET_KEY` has a public default, and the production settings no longer start with it. The rate limits believed any IP address a visitor made up, and the nginx file now replaces it. If you use another proxy, make sure it does the same.

Three are still there.

- Each web process counts for itself, so with three of them a limit of ten can let thirty through. A shared cache would fix that, and this app has none.
- The unsubscribe link works with one click. Some companies have a program that opens every link in an email to check it, and that takes the person off the list.
- If a mail server hangs up at the same person every time, the campaign pauses there every time. Take that person off the list and send the rest.

## Compare them yourself

You need PostgreSQL, the old code on Python 3.6 and this code on Python 3.12, each with its own requirements and `freezegun`.

```sh
git -C colossus-2.1 apply ../colossus-5.2/upgrade/ties.patch
colossus-2.1/venv/bin/pip install pytz==2026.6

OLD=$PWD/colossus-2.1 OLD_PYTHON=$PWD/colossus-2.1/venv/bin/python \
NEW=$PWD/colossus-5.2 NEW_PYTHON=$PWD/colossus-5.2/venv/bin/python \
PG=postgres://me@127.0.0.1:5432 colossus-5.2/upgrade/compare.sh /tmp/compare
```

It took a few minutes on a laptop. It prints every difference and leaves the full list in `/tmp/compare/differences.txt`. The old bugs that were fixed show up there too, unless you check out `49a3ac4` for the new side.

The upgrade, the fixes and the comparison were written by [Claude Code](https://claude.com/claude-code) for Hassan Nadeem. Colossus itself is Vitor Freitas's work, under the MIT license.
