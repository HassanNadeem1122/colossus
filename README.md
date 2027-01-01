# Colossus

[![CI](https://github.com/HassanNadeem1122/colossus/actions/workflows/ci.yml/badge.svg?branch=master)](https://github.com/HassanNadeem1122/colossus/actions/workflows/ci.yml)
[![Server](https://github.com/HassanNadeem1122/colossus/actions/workflows/server.yml/badge.svg?branch=master)](https://github.com/HassanNadeem1122/colossus/actions/workflows/server.yml)
[![Python 3.12](https://img.shields.io/badge/python-3.12-blue)](requirements/base.txt)
[![Django 5.2](https://img.shields.io/badge/django-5.2-0c4b33)](UPGRADE.md)
[![MIT license](https://img.shields.io/badge/license-MIT-blue)](LICENSE)

Send newsletters from your own server. Colossus keeps your mailing lists, sends through any SMTP service and shows you who opened the email and what they clicked.

![The campaigns page, with one newsletter scheduled, two drafts and one sent](docs/screenshots/campaigns.png)

This is a fork of [vitorfs/colossus](https://github.com/vitorfs/colossus) by Vitor Freitas. The original stopped at Django 2.1, which got its last security fix in 2019. I moved it to Django 5.2 and Python 3.12 and fixed some old bugs on the way.

## Features

- Mailing lists, with tags and import from CSV
- Sign-up pages you can edit, with a confirmation email by default
- Email templates you can use again
- Campaigns you send now or schedule for later
- Opens, clicks and countries for each campaign
- Links you can still change after the email has gone out

<table>
  <tr>
    <td width="50%"><img src="docs/screenshots/draft.png" alt="A draft campaign, ready to send or schedule"></td>
    <td width="50%"><img src="docs/screenshots/report.png" alt="The report of a sent campaign, with its open rate and click rate"></td>
  </tr>
</table>

## Try it

You need Python 3.12. It uses a local SQLite file until you point it at PostgreSQL.

```sh
git clone https://github.com/HassanNadeem1122/colossus
cd colossus

python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements/development.txt

python manage.py migrate
python manage.py runserver
```

Open <http://127.0.0.1:8000/setup/> and make your admin account. Scheduling also needs RabbitMQ and Celery running, which the server setup below takes care of.

## What changed in this fork

| | Original | This fork |
|---|---|---|
| Django | 2.1.5 | 5.2.20 |
| Python | 3.6 | 3.12 |
| Known security problems in Django | 32 | 0 |
| Tests | 207 | 273 |

I ran both versions through the same work on copies of one database and compared 5,052 rows afterwards. None were different. Then I restarted the new one partway through a newsletter to see what would happen.

<picture>
  <source media="(prefers-reduced-motion: reduce)" srcset="docs/screenshots/restart-still.png">
  <img src="docs/screenshots/restart.gif" alt="A newsletter going out to 299 people. The app restarts after 182. The other 117 get it afterwards and nobody gets it twice." width="480">
</picture>

Each square is a person. 182 had the email when the app went down, the other 117 got it after, and nobody got two.

[UPGRADE.md](UPGRADE.md) has the rest: what broke that the tests missed, the old bugs, what wasn't tested, and what to check before you move your own copy.

## Run it on a server

The Docker image holds the web server, the Celery worker and the scheduler. You bring PostgreSQL 14 or newer, RabbitMQ and a mail server.

```sh
docker build -t colossus .
docker run -p 8000:8000 --env-file colossus.env colossus
```

Put HTTPS in front of it, and open `/setup/` as soon as it's up. The first visitor there makes the admin account.

<details>
<summary>What goes in <code>colossus.env</code></summary>

```ini
SECRET_KEY=a long random string
ALLOWED_HOSTS=news.example.com
DATABASE_URL=postgres://user:password@host:5432/colossus
CELERY_BROKER_URL=amqp://user:password@host:5672//
EMAIL_HOST=smtp.example.com
EMAIL_PORT=587
EMAIL_HOST_USER=user
EMAIL_HOST_PASSWORD=password
DEFAULT_FROM_EMAIL=news@example.com
```

CSV files that people upload stay inside the container, so a new deploy removes them. The subscribers are in the database.

</details>

For a plain Ubuntu server, [upgrade/server/setup.sh](upgrade/server/setup.sh) installs everything with the files in `bin` and `etc`.

## Working on it

```sh
python manage.py test
```

Every change runs the tests, builds the Docker image, and sets up an Ubuntu server that sends real campaigns to a local mail server.

## License

[MIT](LICENSE). Colossus was written by Vitor Freitas. Hassan Nadeem looks after this fork.
