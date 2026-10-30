#!/bin/sh
# Web container start: bring the database up to date, load the standard recipe library, serve.
set -e
python manage.py migrate --noinput
python manage.py load_library
exec python manage.py runserver 0.0.0.0:8000
