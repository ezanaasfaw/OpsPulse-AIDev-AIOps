FROM python:3.12-slim
WORKDIR /app
COPY app.py dashboard.html ./
ENV PYTHONUNBUFFERED=1 PORT=8000 AIOPS_DATA_DIR=/app/data AIOPS_HOST=0.0.0.0
EXPOSE 8000
HEALTHCHECK --interval=15s --timeout=5s --start-period=20s --retries=3 CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/health',timeout=3)"
CMD ["python", "app.py"]
