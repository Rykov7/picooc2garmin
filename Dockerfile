FROM python:3.12-slim

ENV PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_ROOT_USER_ACTION=ignore \
    GARMIN_TOKENS=/tokens

WORKDIR /app
COPY requirements.txt .
RUN pip install -r requirements.txt

COPY app/ .

ARG APP_VERSION=dev
ENV APP_VERSION=$APP_VERSION

VOLUME /tokens
CMD ["python", "-u", "mail_watcher.py"]
