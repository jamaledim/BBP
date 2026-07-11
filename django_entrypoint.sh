#!/usr/bin/env bash
set -e  # Exit immediately if any command fails

export PYTHONPATH=".:$(realpath /app)"
echo "PYTHONPATH set to: $PYTHONPATH"

cd ./django_app
echo "[+] Configuring Django..."

# Ensure directories exist and have proper permissions
mkdir -p /app/static /app/media /var/log/django
chmod -R 755 /app/static /app/media /var/log/django

# Clear the static directory to prevent stale files
echo "[+] Collecting static files..."
python manage.py collectstatic --noinput #--clear

# Run migrations
echo "[+] Running database migrations..."
python manage.py migrate --noinput


# Start Gunicorn
echo "[+] Starting Gunicorn..."
exec gunicorn core.wsgi:application \
    --bind 0.0.0.0:8000 \
    --workers 3 \
    --threads 1 \
    --timeout 90 \
    --log-level info \
    --access-logfile - \
    --error-logfile -