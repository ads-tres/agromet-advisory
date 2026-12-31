# Debian trixie ships GDAL 3.10, which GeoDjango needs for its newer safety checks.
FROM python:3.12-slim-trixie

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    RUFF_CACHE_DIR=/tmp/ruff

RUN apt-get update \
    && apt-get install -y --no-install-recommends gdal-bin libgdal-dev libgeos-dev libproj-dev \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

COPY requirements.txt requirements-dev.txt ./
ARG INSTALL_DEV=false
RUN if [ "$INSTALL_DEV" = "true" ]; then pip install -r requirements-dev.txt; \
    else pip install -r requirements.txt; fi

COPY . .

# Gather the styles and scripts for a real server. The settings are only for this step.
RUN DJANGO_SECRET_KEY=build PHONE_KEY=build DATABASE_URL=postgis://build@build/build \
    python manage.py collectstatic --noinput

# Photos and voice notes go to /uploads, downloaded maps to /downloads. Keep volumes there.
ENV DJANGO_MEDIA_ROOT=/uploads DOWNLOAD_DIR=/downloads
RUN useradd --create-home --uid 1000 app && mkdir /uploads /downloads \
    && chown -R app:app /app /uploads /downloads
USER app

EXPOSE 8000
CMD ["gunicorn", "config.wsgi:application", "--bind", "0.0.0.0:8000", "--workers", "3"]
