"""Roast Timer settings. Everything can be set from the environment (see .env.example)."""
import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent


def env(name, default=None):
    return os.environ.get(name, default)


def env_bool(name, default=False):
    return env(name, '1' if default else '0').lower() in ('1', 'true', 'yes', 'on')


SECRET_KEY = env('DJANGO_SECRET_KEY', 'dev-only-not-secret')
DEBUG = env_bool('DJANGO_DEBUG', True)
ALLOWED_HOSTS = env('DJANGO_ALLOWED_HOSTS', 'localhost,127.0.0.1').split(',')
CSRF_TRUSTED_ORIGINS = env('DJANGO_CSRF_TRUSTED_ORIGINS', 'http://localhost:8100,http://127.0.0.1:8100').split(',')

INSTALLED_APPS = [
    'django.contrib.admin',
    'django.contrib.auth',
    'django.contrib.contenttypes',
    'django.contrib.sessions',
    'django.contrib.messages',
    'django.contrib.staticfiles',
    'rest_framework',
    'core',
    'recipes',
    'meals',
    'assistant',
    'web',
]

MIDDLEWARE = [
    'django.middleware.security.SecurityMiddleware',
    'whitenoise.middleware.WhiteNoiseMiddleware',
    'django.contrib.sessions.middleware.SessionMiddleware',
    'django.middleware.common.CommonMiddleware',
    'django.middleware.csrf.CsrfViewMiddleware',
    'django.contrib.auth.middleware.AuthenticationMiddleware',
    'django.contrib.messages.middleware.MessageMiddleware',
    'django.middleware.clickjacking.XFrameOptionsMiddleware',
]

ROOT_URLCONF = 'config.urls'
WSGI_APPLICATION = 'config.wsgi.application'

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

DATABASES = {
    'default': {
        'ENGINE': 'django.db.backends.postgresql',
        'NAME': env('DATABASE_NAME', 'roasttimer'),
        'USER': env('DATABASE_USER', 'roasttimer'),
        'PASSWORD': env('DATABASE_PASSWORD', 'roasttimer'),
        'HOST': env('DATABASE_HOST', 'localhost'),
        'PORT': env('DATABASE_PORT', '5432'),
    }
}

AUTH_PASSWORD_VALIDATORS = [
    {'NAME': 'django.contrib.auth.password_validation.MinimumLengthValidator', 'OPTIONS': {'min_length': 8}},
    {'NAME': 'django.contrib.auth.password_validation.CommonPasswordValidator'},
]
LOGIN_URL = '/login/'
LOGIN_REDIRECT_URL = '/'
LOGOUT_REDIRECT_URL = '/'

LANGUAGE_CODE = 'en-gb'
TIME_ZONE = 'Europe/London'
USE_I18N = False
USE_TZ = True

STATIC_URL = '/static/'
STATIC_ROOT = BASE_DIR / 'staticfiles'
# The React build lands in frontend/dist and is served as /static/app/...
STATICFILES_DIRS = [('app', BASE_DIR / 'frontend' / 'dist')]

DEFAULT_AUTO_FIELD = 'django.db.models.BigAutoField'

REST_FRAMEWORK = {
    'DEFAULT_AUTHENTICATION_CLASSES': ['rest_framework.authentication.SessionAuthentication'],
    'DEFAULT_PERMISSION_CLASSES': ['rest_framework.permissions.AllowAny'],
    'DEFAULT_RENDERER_CLASSES': ['rest_framework.renderers.JSONRenderer'],
    'EXCEPTION_HANDLER': 'core.api.exception_handler',
}

# Language model: Claude Haiku 5.5 on Bedrock's EU route, via the Converse API (GPT-6 Luna also supported).
LLM = {
    'model': env('LLM_MODEL', 'eu.anthropic.claude-haiku-5-5'),
    'region': env('LLM_REGION', 'eu-west-1'),
    # Room for long replies (and for Luna's thinking, if LLM_MODEL is switched back to it).
    'max_tokens': int(env('LLM_MAX_TOKENS', '16000')),
    'fake': env_bool('LLM_FAKE', False),
    'access_key_id': env('ASSISTANT_AWS_ACCESS_KEY_ID'),
    'secret_access_key': env('ASSISTANT_AWS_SECRET_ACCESS_KEY'),
    # US dollars per million tokens.
    'prices': {
        'global.openai.gpt-6-luna': {'input': 0.10, 'output': 0.50, 'cache_read': 0.01, 'cache_write': 0.125},
        'eu.anthropic.claude-haiku-5-5': {'input': 0.11, 'output': 0.55, 'cache_read': 0.011, 'cache_write': 0.1375},
    },
}

CHAT_LIMITS = {
    'guest_daily_tokens': int(env('CHAT_GUEST_DAILY_TOKENS', '300000')),
    'user_daily_tokens': int(env('CHAT_USER_DAILY_TOKENS', '2000000')),
    'daily_cost_cap_usd': float(env('CHAT_DAILY_COST_CAP_USD', '5')),
    'max_tool_rounds': int(env('CHAT_MAX_TOOL_ROUNDS', '10')),
}

LOGGING = {
    'version': 1,
    'disable_existing_loggers': False,
    'handlers': {'console': {'class': 'logging.StreamHandler'}},
    'root': {'handlers': ['console'], 'level': 'INFO'},
}

WHITENOISE_USE_FINDERS = True
WHITENOISE_AUTOREFRESH = DEBUG

# The bug button in the chat: saves a screenshot and details to var/bug-reports/ (on by default while DEBUG).
BUG_REPORTS = env_bool('BUG_REPORTS', DEBUG)
BUG_REPORT_DIR = Path(env('BUG_REPORT_DIR', str(BASE_DIR / 'var' / 'bug-reports')))
