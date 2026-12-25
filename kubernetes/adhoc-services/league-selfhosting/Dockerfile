FROM python:3.12-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY league league
COPY templates templates
COPY *.py .
ENV HOME=/tmp
USER 10001
CMD ["gunicorn","--bind","0.0.0.0:8000","--workers","2","wsgi:application"]
