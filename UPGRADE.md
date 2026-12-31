# From Django 2.1 to 5.2

[Colossus](https://github.com/vitorfs/colossus) is a self-hosted app for email newsletters, written by Vitor Freitas. It ran on Django 2.1.5 and Python 3.6. Django 2.1 stopped getting security fixes in December 2019 and Python 3.6 in December 2021. This fork runs on Django 5.2.20 and Python 3.12, and every other package is at the version that was newest on 31 December 2026.

| | Before | After |
|---|---|---|
| Django | 2.1.5 | 5.2.20 |
| Python | 3.6 | 3.12 |
| Published security problems in Django, from pip-audit | 32 | 0 |
| The app's tests | 207 pass | 236 pass |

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

## Old bugs that turned up

These were in the original too. Each has its own commit and a test that fails on the old version.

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
2. Back up the database. There are four migrations. On the test data they ran without changing a value.
3. Django 5.2 needs PostgreSQL 14 or newer. Python 3.12 is required too, and Celery needs its options in a new order. The files in `bin`, `etc` and `Procfile` have it.
4. Error reports still go to `SENTRY_DSN`, now through `sentry-sdk`. Raven also sent a report for every login and logout. Those are no longer sent.

## What wasn't tested

- Mail went to memory, to files or to a small SMTP server on the same laptop. It never went through a real provider or Mailgun.
- A Celery worker sent a campaign to 54 people through a queue made of files. RabbitMQ wasn't tried.
- The production settings ran under gunicorn, with the headers a proxy would send. nginx wasn't there. Heroku wasn't either, only the step that collects its static files.
- In a browser, only the login, one preview and the log-out button were checked by hand.
- The data was made up. A real database has surprises that a script doesn't think of, so try a copy of yours first.

Two weak spots of the original are still there, because changing them changes how people set it up. `SECRET_KEY` has a public default, so always set your own. The rate limits trust the `X-Forwarded-For` header, which a visitor can fake unless your proxy replaces it.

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
