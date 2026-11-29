
from django.contrib import admin
from django.urls import path

# Main URL routes for the project
urlpatterns = [
    path('admin/', admin.site.urls),
]
