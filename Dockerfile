FROM python:3.13-slim

COPY --from=ghcr.io/astral-sh/uv:0.12.15 /uv /usr/local/bin/uv

WORKDIR /app
ENV UV_PYTHON_DOWNLOADS=never \
    PYTHONDONTWRITEBYTECODE=1 \
    HAMSAZ_DATA_DIR=/app/instance

COPY pyproject.toml uv.lock ./
RUN uv sync --locked --no-dev \
    && groupadd --system taraz \
    && useradd --system --gid taraz --create-home taraz \
    && mkdir instance \
    && chown taraz:taraz instance

COPY hamsaz/ hamsaz/

USER taraz
EXPOSE 8080
CMD ["/app/.venv/bin/waitress-serve", "--host=0.0.0.0", "--port=8080", "--call", "hamsaz.web:create_app"]
