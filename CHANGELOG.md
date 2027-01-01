# Changelog

What this fork changed since the last commit of the original, in March 2020. There are no version numbers. [UPGRADE.md](UPGRADE.md) explains the bigger items.

## 1 January 2027

### Security

- jQuery, Bootstrap, Popper, Moment.js and Chart.js are at versions without known problems. They had seven between them.
- The email editor is HugeRTE, in place of TinyMCE 4, which had 19. It's a maintained fork of TinyMCE under the MIT license. TinyMCE's own fixed version is GPL.
- Select2 is gone. It had one, and no page used it.

### Added

- A Dockerfile that runs the web server, the worker and the scheduler.
- CI that sets up an Ubuntu server and sends campaigns through it.
- A license list for the bundled libraries, and a security policy.

### Fixed

- Each list uses its own mail server. The setting was saved before and never used.
- A campaign that loses its mail server is paused, and its page has a button to send the rest. Before, it could stop halfway and say "Sent".
- Two clicks on Send start one job.
- One-click unsubscribe, which Gmail uses, works.
- A wrong address shows "Page Not Found". In the Docker image it crashed.
- CSV files from Excel can have accents in them.
- The code editors have their colors back in the Docker image and on Heroku.
- Links with more than one parameter arrive as they were written.

## 31 December 2026

### Changed

- Django 2.1.5 to 5.2.20, by way of 2.2, 3.2 and 4.2.
- Python 3.6 to 3.12.
- Every other Python package to its newest version. `sentry-sdk` takes the place of Raven.

### Fixed

- Scheduled campaigns go out at their time. Before, one planned for next week went out within a minute.
- Names with a comma, like "Acme, Inc.", no longer stop a campaign.
- Searching the email templates, and adding a subscriber who is already on the list, no longer crash.
- The `List-ID` header is one that mail programs can read.
- Visitors no longer see times in the time zone of whoever used the site before them.
