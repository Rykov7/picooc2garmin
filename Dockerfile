FROM python:3.14-slim-trixie

ENV PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_ROOT_USER_ACTION=ignore \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    GARMIN_TOKENS=/tokens

WORKDIR /app
COPY requirements/requirements.txt .
RUN pip install -r requirements.txt

COPY app/ .

ARG APP_VERSION=dev
ENV APP_VERSION=$APP_VERSION

VOLUME /tokens
CMD ["python", "-u", "mail_watcher.py"]
