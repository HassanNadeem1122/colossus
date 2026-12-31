web: gunicorn colossus.wsgi --log-file -
worker: celery --app=colossus worker --loglevel=INFO
beat: celery --app=colossus beat --loglevel=INFO
