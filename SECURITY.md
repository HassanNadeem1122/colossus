# Security

## Reporting a problem

Please don't describe it in a pull request. Write to me through [my site](https://scribemigrations.pages.dev/contact) and say what you did and what happened. One person looks after this, so a reply may take a few days. If the original project has the same problem, I'll tell its author as well.

Only the newest version on `master` gets fixes.

## Known problems

The upgrade covered Python. The JavaScript in `colossus/static/vendor` is still from 2018. These counts are from [OSV](https://osv.dev) on 1 January 2027.

| Library | Version | Known problems |
|---|---|---|
| TinyMCE, the email editor | 4.7.13 | 19 |
| jQuery | 3.3.1 | 3 |
| Moment.js | 2.22.2 | 2 |
| Bootstrap | 4.2.1 | 1 |
| Chart.js | 2.7.2 | 1 |
| Select2 | 4.0.5 | 1 |

Most of them let someone put a script into a page through text they wrote. I haven't checked which ones can be reached in Colossus. Until they're updated, only give accounts to people you trust, and be careful with email templates from elsewhere.

## Running it safely

- Open `/setup/` as soon as the app is up. The first visitor becomes the admin.
- Put it behind HTTPS.
- Use a long random `SECRET_KEY` and keep it out of the repository.
- Keep PostgreSQL and RabbitMQ off the public internet.
- The limit on sign-ups counts by address. It needs a proxy that passes on the real one, and the nginx file in `etc` does.
