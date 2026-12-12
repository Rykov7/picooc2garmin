FROM python:3.14-slim-trixie

ENV PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_ROOT_USER_ACTION=ignore \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    GARMIN_TOKENS=/tokens

# pinned dependencies first — this layer is cached between code changes
COPY requirements/requirements.txt /tmp/requirements.txt
RUN pip install -r /tmp/requirements.txt

COPY pyproject.toml README.md /src/
COPY requirements/requirements.in /src/requirements/
COPY src /src/src
RUN pip install --no-deps /src && rm -rf /src

RUN useradd --system --uid 10001 --home-dir /nonexistent app \
    && mkdir /tokens && chown app /tokens
USER app

# commit info from CI, shown in the startup banner and Telegram message
ARG APP_VERSION=dev
ARG APP_DATE=
ARG APP_COMMIT=
ENV APP_VERSION=$APP_VERSION APP_DATE=$APP_DATE APP_COMMIT=$APP_COMMIT

VOLUME /tokens
ENTRYPOINT ["watcher"]
