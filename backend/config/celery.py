import os

from celery import Celery

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings.base")

app = Celery("agentqa")
app.config_from_object("django.conf:settings", namespace="CELERY")  # reads every CELERY_* setting
app.autodiscover_tasks()  # finds tasks.py in each installed app
