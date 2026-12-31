# Colossus

[![CI](https://github.com/HassanNadeem1122/colossus/actions/workflows/ci.yml/badge.svg?branch=master)](https://github.com/HassanNadeem1122/colossus/actions/workflows/ci.yml)

This is a fork of [vitorfs/colossus](https://github.com/vitorfs/colossus) that runs on Django 5.2 and Python 3.12. The original stopped at Django 2.1 and Python 3.6. [UPGRADE.md](UPGRADE.md) says what changed, how the two versions were compared, how it did on a real server and what to check before you deploy it.

Self-hosted email marketing solution. Compatible with any SMTP email service.

## Screenshots

![Colossus new campaign](https://colossus.readthedocs.io/en/latest/_images/colossus-new-campaign.png)

![Colossus campaigns](https://colossus.readthedocs.io/en/latest/_images/colossus-campaigns.png)

[More Colossus screenshots.](https://colossus.readthedocs.io/en/latest/features.html#screenshots)

## Features

* Create and manage multiple mailing lists;
* Import lists from other providers (csv files or paste email addresses);
* Create reusable email templates;
* Customize sign up pages (subscribe, unsubscribe, thank you page, etc.);
* Default double opt-in for sign ups;
* Schedule email campaign to send on a specific date and time;
* Track email opens and clicks;
* Change link URL after email is sent;
* Reports with geolocation;
* Compatible with Mailgun, SendGrid, Mandrill, or any other SMTP email service.

## Quickstart

If you want to have a quick look or just run the project locally, you can get started by either forking this repository
or just cloning it directly:

```commandline
git clone https://github.com/HassanNadeem1122/colossus.git
```

Ideally, create a [virtualenv](https://docs.python-guide.org/dev/virtualenvs/) and install the projects dependencies:

```commandline
pip install -r requirements/development.txt
```

Create a local database:

```commandline
python manage.py migrate
```

Start development server:

```commandline
python manage.py runserver
```

Open your browser and access the setup page to create an admin account:

```commandline
http://127.0.0.1:8000/setup/
```

PS: Campaign scheduling will not work out-of-the-box. You need to install a message broker and [setup Celery](https://simpleisbetterthancomplex.com/tutorial/2017/08/20/how-to-use-celery-with-django.html) properly.

## Run it on a server

The `Dockerfile` puts the web server, the Celery worker and the scheduler in one container. It needs PostgreSQL, RabbitMQ and a mail server.

```commandline
docker build -t colossus .
docker run -p 8000:8000 --env-file colossus.env colossus
```

`colossus.env` holds the settings:

```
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

It expects HTTPS from the proxy in front of it, which a host like Railway gives you. Open `/setup/` as soon as it is up, because the first visitor there makes the admin account. CSV files that people upload stay inside the container, so a new deploy removes them. The subscribers are in the database.

To use a plain Ubuntu server instead, start from the files in `bin` and `etc`. [upgrade/server/setup.sh](upgrade/server/setup.sh) installs everything with them.

## Tech Specs

* Python 3.12
* Django 5.2
* PostgreSQL 14 or newer
* Celery 5.7
* RabbitMQ 3.12
* Bootstrap 4 
* jQuery 3.3

PostgreSQL and RabbitMQ are soft dependencies. Other databases (supported by Django) can easily be used as well as other 
message broker compatible with Celery.

The jQuery library is more of a Bootstrap dependency. There is very little JavaScript code in the project. For the most 
part the code base is just plain Django and HTML templates. 

Complete list of Python dependencies can be found in the requirements files.

## Documentation

This is just a pre-release of the project and I still have to work on a proper documentation and user guides.

For now you will only find documentation of the internal APIs in the source code.

[colossus.readthedocs.io](https://colossus.readthedocs.io)

## Who's using Colossus?

Right now just myself. I'm currently using it for my blog newsletter at [simpleisbetterthancomplex.com](https://simpleisbetterthancomplex.com/).

Here is how my sign up page looks like: [sibt.co/newsletter](https://sibt.co/newsletter)

## License

The source code is released under the [MIT License](https://github.com/vitorfs/colossus/blob/master/LICENSE).
