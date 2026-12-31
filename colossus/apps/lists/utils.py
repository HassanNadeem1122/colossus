import csv
from datetime import datetime, timezone
from io import StringIO
from typing import Iterator, List


def read_csv(path: str) -> Iterator[List[str]]:
    """
    Read a CSV file the way spreadsheet programs write them.

    Excel saves in the Windows encoding unless it is told to use UTF-8, and
    with semicolons where the comma is the decimal sign. Empty lines are left
    out.
    """
    try:
        with open(path, encoding='utf-8-sig', newline='') as csvfile:
            text = csvfile.read()
    except UnicodeDecodeError:
        with open(path, encoding='cp1252', errors='replace', newline='') as csvfile:
            text = csvfile.read()
    first = text.split('\n', 1)[0]
    delimiter = next((sign for sign in ',;\t' if sign in first), ',')
    rows = csv.reader(StringIO(text, newline=''), delimiter=delimiter)
    return (row for row in rows if any(cell.strip() for cell in row))


def convert_date(str_date: str) -> datetime:
    date = datetime.strptime(str_date.strip(), '%Y-%m-%d %H:%M:%S')
    return date.replace(tzinfo=timezone.utc)


def normalize_email(email: str) -> str:
    from colossus.apps.subscribers.models import Subscriber
    return Subscriber.objects.normalize_email(email)


def normalize_text(text: str) -> str:
    if text is None:
        return ''
    text = str(text)
    text = ' '.join(text.split())
    return text
