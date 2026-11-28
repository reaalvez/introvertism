# syntax=docker/dockerfile:1

FROM python:3.13-slim AS runtime

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PYTHONPATH=/app

WORKDIR /app

# Install runtime and solver dependencies declared in pyproject.toml
COPY pyproject.toml README.md ./
RUN python -c "import pathlib, subprocess, sys, tomllib; data = tomllib.loads(pathlib.Path('pyproject.toml').read_text(encoding='utf-8'))['project']; pkgs = data['dependencies'] + data['optional-dependencies']['solver']; subprocess.check_call([sys.executable, '-m', 'pip', 'install', '--no-cache-dir', *pkgs])"

COPY app ./app

RUN groupadd --system appgroup \
    && useradd --system --gid appgroup --create-home appuser \
    && chown -R appuser:appgroup /app

USER appuser

EXPOSE 8000

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
