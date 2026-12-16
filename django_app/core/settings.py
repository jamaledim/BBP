"""
Django settings for the project.
"""

import os
import sys
from dotenv import load_dotenv
from pathlib import Path

# -------------- PATH CONFIGURATION --------------
# Build paths inside the project like this: BASE_DIR / 'subdir'.
BASE_DIR = Path(__file__).resolve().parent.parent
PROJECT_ROOT = BASE_DIR.parent 
sys.path.insert(0, str(PROJECT_ROOT))

# Load environment variables
ENV_FILE_PATH = PROJECT_ROOT / ".env"
load_dotenv(ENV_FILE_PATH)

# -------------- CORE CONFIGURATION --------------
# SECURITY WARNING: keep the secret key used in production secret!
SECRET_KEY = os.getenv("DJANGO_SECRET_KEY")

# SECURITY WARNING: don't run with debug turned on in production!
DEBUG = os.getenv('DEBUG', 'False') == 'True'

ALLOWED_HOSTS = os.getenv("DJANGO_ALLOWED_HOSTS").split(", ")
CSRF_TRUSTED_ORIGINS = os.getenv("DJANGO_CSRF_TRUSTED_ORIGINS").split(", ")

# -------------- APPLICATION DEFINITION --------------
INSTALLED_APPS = [
    'django.contrib.admin',
    'django.contrib.auth',
    'django.contrib.contenttypes',
    'django.contrib.sessions',
    'django.contrib.messages',
    'django.contrib.staticfiles',
    # Third-party apps
    'corsheaders',
    'django_hosts',
    "django_extensions",
    "django_celery_beat",
    # Local apps
    "django_app.apps.bxss",
    "django_app.apps.authentication",
    "django_app.apps.dashboard",
    "django_app.apps.webhook",
    "django_app.apps.filemanager",
    "django_app.apps.controlpanel",
    "django_app.apps.bughound",
]

MIDDLEWARE = [
    'corsheaders.middleware.CorsMiddleware',
    'django_hosts.middleware.HostsRequestMiddleware',
    'django.middleware.security.SecurityMiddleware',
    "whitenoise.middleware.WhiteNoiseMiddleware",
    'django.contrib.sessions.middleware.SessionMiddleware',
    'django.middleware.common.CommonMiddleware',
    'django.middleware.csrf.CsrfViewMiddleware',
    'django.contrib.auth.middleware.AuthenticationMiddleware',
    'django.contrib.messages.middleware.MessageMiddleware',
    'django.middleware.clickjacking.XFrameOptionsMiddleware',
    'django_hosts.middleware.HostsResponseMiddleware',
]

ROOT_URLCONF = 'core.urls'

# -------------- TEMPLATES CONFIGURATION --------------
# CORS_ALLOWED_ORIGINS = [
#     "https://your-dashboard-domain.com",
# ]
CORS_ALLOW_ALL_ORIGINS = True

# -------------- TEMPLATES CONFIGURATION --------------
TEMPLATES = [
    {
        'BACKEND': 'django.template.backends.django.DjangoTemplates',
        'DIRS': [],
        'APP_DIRS': True,
        'OPTIONS': {
            'context_processors': [
                'django.template.context_processors.request',
                'django.contrib.auth.context_processors.auth',
                'django.contrib.messages.context_processors.messages',
            ],
        },
    },
]

# -------------- WSGI CONFIGURATION --------------
WSGI_APPLICATION = 'core.wsgi.application'

# -------------- DATABASE CONFIGURATION --------------
DATABASES = {
    'default': {
        'ENGINE': 'django.db.backends.postgresql',
        'NAME': os.getenv("POSTGRES_DB"),
        'USER': os.getenv("POSTGRES_USER"),
        'PASSWORD': os.getenv("POSTGRES_PASSWORD"),
        'HOST': 'db',
        'PORT': '5432'
    }
}

# -------------- CACHES CONFIGURATION --------------
CACHES = {
    "default": {
        "BACKEND": "django.core.cache.backends.locmem.LocMemCache",
        "LOCATION": "unique-watchtower-cache",
    }
}

# -------------- PASSWORD VALIDATION --------------
AUTH_PASSWORD_VALIDATORS = [
    {
        'NAME': 'django.contrib.auth.password_validation.UserAttributeSimilarityValidator',
    },
    {
        'NAME': 'django.contrib.auth.password_validation.MinimumLengthValidator',
    },
    {
        'NAME': 'django.contrib.auth.password_validation.CommonPasswordValidator',
    },
    {
        'NAME': 'django.contrib.auth.password_validation.NumericPasswordValidator',
    },
]

# -------------- INTERNATIONALIZATION --------------
LANGUAGE_CODE = 'en-us'
TIME_ZONE = 'UTC'
USE_I18N = True
USE_TZ = True

# -------------- STATIC FILES (CSS, JavaScript, Images) --------------
STATIC_URL = '/static/'
STATIC_ROOT = '/app/django_app/staticfiles' if os.getenv('ENV') != 'local' else BASE_DIR / 'staticfiles'
STATICFILES_DIRS = [
    BASE_DIR / 'static'
]

MEDIA_URL = '/media/'
MEDIA_ROOT = '/app/media'

STORAGES = {
    "default": {
        "BACKEND": "django.core.files.storage.FileSystemStorage",
        "OPTIONS": {
            "location": MEDIA_ROOT,
        },
    },
    "staticfiles": {
        "BACKEND": "whitenoise.storage.CompressedManifestStaticFilesStorage",
    },
}

# -------------- DJANGO HOSTS CONFIGURATION --------------
ROOT_HOSTCONF = 'core.hosts'
DEFAULT_HOST = 'root'

# -------------- CELERY CONFIGURATION --------------
CELERY_BROKER_URL = os.getenv("CELERY_BROKER_URL")
CELERY_RESULT_BACKEND = os.getenv('CELERY_RESULT_BACKEND')
CELERY_BEAT_SCHEDULER ='django_celery_beat.schedulers:DatabaseScheduler'
CELERY_ACCEPT_CONTENT = ['json']
CELERY_TASK_SERIALIZER = 'json'
CELERY_RESULT_SERIALIZER = 'json'
CELERY_TIMEZONE = TIME_ZONE
CELERY_TASK_ROUTES = {
    'django_app.apps.controlpanel.tasks.watch_fresh.*': {'queue': 'watch_fresh'},
    'django_app.apps.bughound.tasks.*': {'queue': 'bughound'},
}

# Task time limits — soft sends SIGUSR1, hard sends SIGTERM
CELERY_TASK_SOFT_TIME_LIMIT = 57600  # 16 hours (was 8h — httpx scans can exceed 8h across retries)
CELERY_TASK_TIME_LIMIT = 64800       # 18 hours hard limit

# Reliability: re-queue tasks if worker is lost, reject on premature exit
CELERY_TASK_ACKS_LATE = True
CELERY_WORKER_REJECT_ON_WORKER_LOST = True  # re-queue task if worker process dies
CELERY_WORKER_MAX_TASKS_PER_CHILD = 50     # restart child after 50 tasks to curb memory growth

# With acks_late the broker redelivers a message that has not been acked within
# the visibility timeout. Celery's default is 1 hour, which is shorter than the
# bughound fetch (~65 min) and far shorter than the scan tasks, so those tasks
# were executed twice. Keep it above the hard task time limit.
CELERY_BROKER_TRANSPORT_OPTIONS = {
    'visibility_timeout': 72000,  # 20 hours, above CELERY_TASK_TIME_LIMIT (18h)
}

# Auto-expire task results from backend (Redis) after 1 day
CELERY_RESULT_EXPIRES = 86400

# -------------- SECURITY CONFIGURATION --------------
# SECURE_SSL_REDIRECT = True
DATA_UPLOAD_MAX_MEMORY_SIZE = 10485760  # maximum request size 10MB

# Trust X-Forwarded-Proto from nginx so request.is_secure() works behind TLS proxy
SECURE_PROXY_SSL_HEADER = ('HTTP_X_FORWARDED_PROTO', 'https')

# Authentication
LOGIN_URL = "/"

# CSRF Configuration
CSRF_COOKIE_SECURE = True
CSRF_COOKIE_HTTPONLY = False
CSRF_COOKIE_DOMAIN = f".{os.getenv('DOMAIN')}"   

# Session Configuration
SESSION_COOKIE_SECURE = True
SESSION_COOKIE_HTTPONLY = True
SESSION_COOKIE_DOMAIN = f".{os.getenv('DOMAIN')}" 

# -------------- LOGGING CONFIGURATION --------------
LOGGING = {
    'version': 1,
    'disable_existing_loggers': False,
    'formatters': {
        'verbose': {
            'format': '%(asctime)s [%(levelname)s] %(module)s:%(lineno)d - %(message)s'
        },
        'simple': {
            'format': '%(levelname)s %(message)s'
        },
    },
    'handlers': {
        'console': {
            'level': 'INFO',
            'class': 'logging.StreamHandler',
            'formatter': 'verbose',
            'stream': 'ext://sys.stdout',
        },
        'file': {
            'level': 'DEBUG',
            'class': 'logging.handlers.RotatingFileHandler',
            'filename': '/var/log/django/django.log',
            'maxBytes': 1024 * 1024 * 5,  # 5 MB
            'backupCount': 5,
            'formatter': 'verbose',
        },
        'celery': {
            'level': 'INFO',
            'class': 'logging.StreamHandler',
        },        
    },
    'loggers': {
        'django': {
            'handlers': ['console'],
            'level': 'INFO',
            'propagate': True,
        },
        'bxss': {
            'handlers': ['console'],
            'level': 'DEBUG',
            'propagate': False,
        },
        'authentication': {
            'handlers': ['console'],
            'level': 'DEBUG',
            'propagate': False,
        },
        'dashboard': {
            'handlers': ['console'],
            'level': 'DEBUG',
            'propagate': False,
        },
        'webhook': {
            'handlers': ['console'],
            'level': 'DEBUG',
            'propagate': False,
        },
        'celery': {
            'handlers': ['celery'],
            'level': 'INFO',
            'propagate': True,
        },
    },
}

# -------------- MISCELLANEOUS --------------
DEFAULT_AUTO_FIELD = 'django.db.models.BigAutoField'