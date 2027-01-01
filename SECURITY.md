# Security

## Reporting a problem

Please don't describe it in a pull request. Write to me through [my site](https://scribemigrations.pages.dev/contact) and say what you did and what happened. One person looks after this, so a reply may take a few days. If the original project has the same problem, I'll tell its author as well.

Only the newest version on `master` gets fixes.

## Browser libraries

They are in `colossus/static/vendor`. On 1 January 2027 I updated the ones with known security problems and looked all of them up on [OSV](https://osv.dev). It lists none for these versions. `flag-icon` isn't in that count, because nobody wrote down its version. It's only flags and a style sheet.

Nothing tells you when a new problem is found, so look them up again from time to time. Bootstrap 4, Chart.js 2 and Popper 1 work, but their authors have moved on to newer major versions.

The email editor cleans what it loads. An email template can still hold any HTML, because that's its job, so be careful with templates from elsewhere.

## Running it safely

- Open `/setup/` as soon as the app is up. The first visitor becomes the admin.
- Put it behind HTTPS.
- Use a long random `SECRET_KEY` and keep it out of the repository.
- Keep PostgreSQL and RabbitMQ off the public internet.
- The limit on sign-ups counts by address. It needs a proxy that passes on the real one, and the nginx file in `etc` does.
