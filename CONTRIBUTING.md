# Contributing

Bug reports, fixes and docs are welcome.

This is a fork, and issues are turned off here. For a small fix, send a pull request. For a question or a bigger change, write to me first through [my site](https://scribemigrations.pages.dev/contact).

If the bug is also in the [original project](https://github.com/vitorfs/colossus), you can report it there too. Please don't ask its author about problems that only this version has.

## Setup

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

## Checks

CI runs all of these, and you can run them too.

```sh
python manage.py test
python manage.py makemigrations --check --dry-run
flake8 colossus upgrade
isort --check-only colossus
mypy colossus
```

The tests use SQLite unless you set `DATABASE_URL`. CI runs them on PostgreSQL as well. It also builds the Docker image, and sets up a whole Ubuntu server with nginx, RabbitMQ and Postfix to send real campaigns on.

## Pull requests

- One topic for each pull request.
- If you fix a bug, add a test that fails without the fix.
- If you change a model, add the migration.
- If you touch anything that sends email, say what happens when the mail server goes away in the middle. Nobody should get the same newsletter twice.
- If people will notice the change, add a line to [CHANGELOG.md](CHANGELOG.md).

One person looks after this, so a review can take a few days.

Everyone here follows the [code of conduct](CODE_OF_CONDUCT.md). Your contribution is published under the [MIT license](LICENSE).
