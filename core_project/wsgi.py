
import os
from django.core.wsgi import get_wsgi_application

# Load the Django project settings
os.environ.setdefault(
    'DJANGO_SETTINGS_MODULE',
    'core_project.settings'
)

# Create the WSGI application
application = get_wsgi_application()
