# Colossus

[![CI](https://github.com/HassanNadeem1122/colossus/actions/workflows/ci.yml/badge.svg?branch=master)](https://github.com/HassanNadeem1122/colossus/actions/workflows/ci.yml)
[![Server](https://github.com/HassanNadeem1122/colossus/actions/workflows/server.yml/badge.svg?branch=master)](https://github.com/HassanNadeem1122/colossus/actions/workflows/server.yml)
[![MIT license](https://img.shields.io/badge/license-MIT-blue)](LICENSE)

[Screenshots](docs/screenshots/README.md) | [What changed](UPGRADE.md) | [Changelog](CHANGELOG.md) | [Original project](https://github.com/vitorfs/colossus)

<picture>
  <source media="(prefers-reduced-motion: reduce)" srcset="docs/restart-still.png">
  <img src="docs/restart.gif" alt="A newsletter going out to 299 people. The app restarts after 182. The other 117 get it afterwards and nobody gets it twice." width="100%">
</picture>

Each square is a person getting a newsletter. I restarted the app partway through to see what would happen. Everyone still got it, and nobody got it twice.

## What is Colossus?

Colossus is a newsletter app you run on your own server. It keeps your mailing lists, sends your emails through any SMTP service, and shows who opened them and what they clicked. The subscribers stay in your own database.

Vitor Freitas wrote it on Django 2.1, which has had no security fixes since 2019. This fork runs on Django 5.2 and Python 3.12.

## Features

- Mailing lists with tags and CSV import
- Sign-up pages you can edit, with a confirmation email
- Reusable email templates
- Campaigns you send now or schedule
- Opens, clicks and countries for every campaign
- Links you can still fix after an email has gone out
- One-click unsubscribe, the kind Gmail asks big senders for
- A different mail server for each list, if you want one

## Getting started

You need Python 3.12.

```sh
git clone https://github.com/HassanNadeem1122/colossus
cd colossus
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements/development.txt
python manage.py migrate
python manage.py runserver
```

Then open <http://127.0.0.1:8000/setup/> and make your account. Your data goes into a local SQLite file. To schedule campaigns you also need RabbitMQ and Celery.

## What changed

| | Original | This fork |
|---|---|---|
| Django | 2.1.5 | 5.2.20 |
| Python | 3.6 | 3.12 |
| Known security problems in Django | 32 | 0 |
| Tests | 207 | 275 |

I put both versions through the same work and compared their databases. All 5,052 rows matched. A few old bugs are fixed too, like scheduled campaigns going out right away.

[UPGRADE.md](UPGRADE.md) has the whole story, including what I didn't test. Read it before you move an existing install.

## Requirements

| | To try it | On a server |
|---|---|---|
| Python | 3.12 | 3.12, or only Docker |
| Database | SQLite, nothing to install | PostgreSQL 14 or newer |
| RabbitMQ | Only for scheduled campaigns | Yes |
| Email | Printed in the terminal | Any SMTP server |

## Deploying

The Docker image runs the web server, the worker and the scheduler. It needs PostgreSQL 14 or newer, RabbitMQ and an SMTP server.

```sh
docker build -t colossus .
docker run -p 8000:8000 --env-file colossus.env colossus
```

Put it behind HTTPS and open `/setup/` right away, because the first visitor becomes the admin.

<details>
<summary>Example <code>colossus.env</code></summary>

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

Uploaded CSV files live inside the container and go away with it. Subscribers are safe in the database.

</details>

On plain Ubuntu, [upgrade/server/setup.sh](upgrade/server/setup.sh) installs everything for you.

## Before you use it

- The browser libraries are from 2018 and some have known security problems, mainly the email editor. Only give accounts to people you trust. [SECURITY.md](SECURITY.md) has the list.
- The location data is from 2018 too, so countries can be wrong for newer addresses.
- The biggest campaign I sent had 1,000 people, and it never went through a real email provider.

## How the code is organised

| Folder | What's in it |
|---|---|
| [`colossus/apps`](colossus/apps) | One Django app each for lists, subscribers, campaigns, templates, accounts and notifications |
| [`docs`](docs) | The original documentation, and the screenshots |
| [`requirements`](requirements) | Python packages for production, tests and development |
| [`bin`](bin) and [`etc`](etc) | Start scripts, and settings for nginx and supervisor |
| [`upgrade`](upgrade) | The tools that compared the two versions |

## Contributing

Bug reports and pull requests are welcome. [CONTRIBUTING.md](CONTRIBUTING.md) has the setup and the checks. Please follow the [code of conduct](CODE_OF_CONDUCT.md).

Found a security problem? [SECURITY.md](SECURITY.md) says where to write.

## License

[MIT](LICENSE). Colossus was made by [Vitor Freitas](https://github.com/vitorfs). Libraries by other people are listed in [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md).

This product includes GeoLite2 data created by MaxMind, available from <https://www.maxmind.com>.
