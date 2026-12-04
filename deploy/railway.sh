#!/bin/sh
set -eu

: "${RAILWAY_VOLUME_MOUNT_PATH:?Attach the ModelLens data volume before starting the service}"
export MODELLENS_DATA_DIR="$RAILWAY_VOLUME_MOUNT_PATH/modellens"
export DJANGO_SETTINGS_MODULE=model_lens_project.hosted_settings DJANGO_DEBUG=0
export DJANGO_TRUST_PROXY_SSL_HEADER=1
install -d -m 0700 -o app -g app "$RAILWAY_VOLUME_MOUNT_PATH" "$MODELLENS_DATA_DIR"
runuser -u app -- python manage.py migrate --noinput
exec runuser -u app -- gunicorn model_lens_project.wsgi:application --bind "0.0.0.0:${PORT:-8000}" --workers 1 --threads 4 --timeout 60
