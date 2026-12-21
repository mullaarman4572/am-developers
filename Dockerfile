# Use official lightweight Python 3.11 image
FROM python:3.11-slim

# Allow statements and log messages to immediately appear in logs
ENV PYTHONUNBUFFERED=1
ENV PYTHONDONTWRITEBYTECODE=1
ENV PORT=8080
ENV DB_BACKEND=auto

WORKDIR /app

# Install Python dependencies
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copy only the root Flask application (never the nested legacy folder)
COPY app.py database.py email_service.py assistant_service.py database.db ./
COPY templates ./templates
COPY static ./static

# Expose default port (Render injects PORT dynamically at runtime)
EXPOSE 8080

# Run the production WSGI server bound to Render/container PORT
CMD ["sh", "-c", "exec gunicorn --bind 0.0.0.0:${PORT:-8080} --workers 1 --threads 8 --timeout 120 --access-logfile - --error-logfile - app:app"]
