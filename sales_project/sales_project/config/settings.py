"""
Django settings for config project.
"""

from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent

SECRET_KEY = 'django-insecure-f2kemlg*hl%fw0uwpf7tsmod3x5fujf8v(_gfat=9c7dzk&j=^'
DEBUG = True
ALLOWED_HOSTS = []

INSTALLED_APPS = [
    'django.contrib.admin',
    'django.contrib.auth',
    'django.contrib.contenttypes',
    'django.contrib.sessions',
    'django.contrib.messages',
    'django.contrib.staticfiles',
    
    'billing',
    'purchasing',
    'security',
    
    'creditos_ventas',
    'creditos_compras',
    'notifications',
    'paypal_integration',
    'electronic_invoice',
    
    'debug_toolbar',
    'django_extensions',
]

MIDDLEWARE = [
    'django.middleware.security.SecurityMiddleware',
    'django.contrib.sessions.middleware.SessionMiddleware',
    'django.middleware.common.CommonMiddleware',
    'django.middleware.csrf.CsrfViewMiddleware',
    'django.contrib.auth.middleware.AuthenticationMiddleware',
    'django.contrib.messages.middleware.MessageMiddleware',
    'django.middleware.clickjacking.XFrameOptionsMiddleware',
    'debug_toolbar.middleware.DebugToolbarMiddleware',
]

ROOT_URLCONF = 'config.urls'

TEMPLATES = [
    {
        'BACKEND': 'django.template.backends.django.DjangoTemplates',
        'DIRS': [BASE_DIR / 'templates'],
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

WSGI_APPLICATION = 'config.wsgi.application'

DATABASES = {
    'default': {
        'ENGINE': 'django.db.backends.sqlite3',
        'NAME': BASE_DIR / 'dbA1.sqlite3',
    }
}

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

LANGUAGE_CODE = 'es-ec'
TIME_ZONE = 'America/Guayaquil'
USE_I18N = True
USE_TZ = True

STATIC_URL = 'static/'
MEDIA_URL = '/media/'
MEDIA_ROOT = BASE_DIR / 'media'

LOGIN_REDIRECT_URL = '/'
LOGOUT_REDIRECT_URL = '/accounts/login/'
LOGIN_URL = '/accounts/login/'


# ============================================================
# CONFIGURACIÓN DE CORREO - CORREGIDA ✅
# ============================================================
EMAIL_BACKEND = 'django.core.mail.backends.smtp.EmailBackend'
EMAIL_HOST = 'smtp.gmail.com'
EMAIL_PORT = 587
EMAIL_USE_TLS = True

# ⚠️ DATOS DE MARCOS DAVID MEDINA LOPEZ
EMAIL_HOST_USER = 'medinalopezmarcosdavid71@gmail.com'
EMAIL_HOST_PASSWORD = 'pjrc inop bvsi ijza'
DEFAULT_FROM_EMAIL = '"Minimarket Murcielago SA" <medinalopezmarcosdavid71@gmail.com>'


# ============================================================
# CONFIGURACIÓN PAYPAL
# ============================================================
PAYPAL_CLIENT_ID = 'ARH6zeOgOGqNVH4meI0hrff-7Xot8BaucLc4bpZefi9T0_6cX08h0grJENNz21EXmkUtvO_sXLiGoskC'
PAYPAL_CLIENT_SECRET = 'EAcGDfUSbatXLqg6bghnGN-gdoU3v5LsNU2v8p8MsNKTTeAg3tnbUjYwxJnLADngrRNAnonOw1jDB9oY'
PAYPAL_MODE = 'sandbox'


# ============================================================
# CONFIGURACIÓN FACTURACIÓN ELECTRÓNICA SRI
# ============================================================
SRI_AMBIENTE = '1'
SRI_TIPO_EMISION = '1'
SRI_CLAVE_ACCESO = 'clave_generada_por_sri'
SRI_CERTIFICADO_PATH = 'media/certificados/certificado.p12'
SRI_CERTIFICADO_PASSWORD = 'password_del_certificado'
SRI_RUC = '1234567890001'
SRI_RAZON_SOCIAL = 'Minimarket Murciélago S.A.'
SRI_NOMBRE_COMERCIAL = 'Minimarket Murciélago'
SRI_DIRECCION = 'Av. Principal #123, Quito - Ecuador'


# ============================================================
# CONFIGURACIÓN INTERNAL_IPS PARA DEBUG TOOLBAR
# ============================================================
INTERNAL_IPS = [
    '127.0.0.1',
]