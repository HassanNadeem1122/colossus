FROM python:3.12-slim

ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1
WORKDIR /app

COPY requirements.txt ./
COPY requirements ./requirements
RUN pip install --no-cache-dir -r requirements.txt

COPY . .
RUN useradd --system --create-home colossus && mkdir -p media staticfiles && chown -R colossus media staticfiles
USER colossus

ENV DJANGO_SETTINGS_MODULE=colossus.heroku_settings CELERY_TASK_ALWAYS_EAGER=False DEBUG=False PORT=8000
EXPOSE 8000
CMD ["bash", "bin/start_all"]
