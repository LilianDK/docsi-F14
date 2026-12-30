# Gehärtete Grundlage: Docker Hardened Images. Kostenlos, vor dem ersten Bau einmal anmelden: docker login dhi.io
FROM dhi.io/uv:0-debian13 AS uv

# Bauen: mit Shell, als root
FROM dhi.io/python:3.12-debian13-dev AS build
ENV UV_COMPILE_BYTECODE=1 UV_LINK_MODE=copy UV_NO_CACHE=1 UV_PYTHON_DOWNLOADS=never
COPY --from=uv /usr/local/bin/uv /usr/local/bin/uv
WORKDIR /srv
COPY requirements.txt constraints.txt ./
RUN uv venv --python /usr/bin/python3.12 .venv && uv pip install -r requirements.txt -c constraints.txt
RUN mkdir -p /dirs/data

# Laufen: ohne Shell, ohne Paketverwaltung, als Benutzer nonroot (65532)
FROM dhi.io/python:3.12-debian13
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 DATA_DIR=/data PATH=/srv/.venv/bin:$PATH
WORKDIR /srv
COPY --from=build /srv/.venv ./.venv
COPY --from=build --chown=65532:65532 /dirs/ /
COPY . .
USER 65532:65532
EXPOSE 8000
CMD ["python", "-m", "uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8000"]
