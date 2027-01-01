# Colossus

[![CI](https://github.com/HassanNadeem1122/colossus/actions/workflows/ci.yml/badge.svg?branch=master)](https://github.com/HassanNadeem1122/colossus/actions/workflows/ci.yml)
[![Server](https://github.com/HassanNadeem1122/colossus/actions/workflows/server.yml/badge.svg?branch=master)](https://github.com/HassanNadeem1122/colossus/actions/workflows/server.yml)
[![MIT license](https://img.shields.io/badge/license-MIT-blue)](LICENSE)

[Screenshots](docs/screenshots/README.md) | [What changed](UPGRADE.md) | [Original project](https://github.com/vitorfs/colossus)

A newsletter app you run on your own server. It keeps your mailing lists, sends through any SMTP service, and shows who opened an email and what they clicked.

<picture>
  <source media="(prefers-reduced-motion: reduce)" srcset="docs/restart-still.png">
  <img src="docs/restart.gif" alt="A newsletter going out to 299 people. The app restarts after 182. The other 117 get it afterwards and nobody gets it twice." width="100%">
</picture>

Each square is a person getting a newsletter. I restarted the app partway through to see what would happen. Everyone still got it, and nobody got it twice.

Vitor Freitas wrote Colossus on Django 2.1, which has had no security fixes since 2019. This fork runs on Django 5.2 and Python 3.12.

## Features

- Mailing lists with tags and CSV import
- Sign-up pages you can edit, with a confirmation email
- Reusable email templates
- Campaigns you send now or schedule
- Opens, clicks and countries for every campaign
- Links you can still fix after an email has gone out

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
| Tests | 207 | 273 |

I put both versions through the same work and compared their databases. All 5,052 rows matched. A few old bugs are fixed too, like scheduled campaigns going out right away.

[UPGRADE.md](UPGRADE.md) has the whole story, including what I didn't test. Read it before you move an existing install.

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

## Contributing

Pull requests are welcome. Run the tests with `python manage.py test`.

## License

[MIT](LICENSE). Colossus was made by [Vitor Freitas](https://github.com/vitorfs).
