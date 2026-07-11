# django_app/__init__.py
from django_app.worker.celery import app as celery_app

__all__ = ['celery_app']