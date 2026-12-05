FROM python:3.13-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
WORKDIR /app
COPY requirements.txt requirements-postgres.txt ./
RUN pip install --no-cache-dir -r requirements-postgres.txt && groupadd -g 10001 voiceflow && useradd -u 10001 -g voiceflow -m voiceflow && mkdir -p /app/data && chown voiceflow:voiceflow /app/data
COPY --chown=voiceflow:voiceflow voiceflow ./voiceflow
COPY --chown=voiceflow:voiceflow web ./web
COPY --chown=voiceflow:voiceflow app.py manage.py ./
USER voiceflow
EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=5s --start-period=15s CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/ready',timeout=4)" || exit 1
CMD ["python","-m","uvicorn","app:app","--host","0.0.0.0","--port","8000","--workers","1","--ws-max-size","65536","--no-access-log"]
