FROM python:3.10-slim

WORKDIR /app
COPY . /app
COPY cert.pem /app/cert.pem
COPY key.pem /app/key.pem

# Install dependencies
RUN pip install flask elasticsearch

# Expose HTTPS port
EXPOSE 5000
EXPOSE 5062
# Start the Flask app with TLS
CMD ["python3", "app.py"]

