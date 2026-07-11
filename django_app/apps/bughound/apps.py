from django.apps import AppConfig


class BughoundConfig(AppConfig):
    default_auto_field = 'django.db.models.BigAutoField'
    name = 'django_app.apps.bughound'
    label = 'bughound'

    def ready(self):
        try:
            from mongoengine import connect
            connect(db="bbpanel-watch", host="watch-mongo", port=27017, alias="default")
        except Exception:
            pass
