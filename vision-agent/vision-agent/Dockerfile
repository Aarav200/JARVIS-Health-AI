FROM python:3.10-slim

# System libraries required by OpenCV / MediaPipe at runtime.
RUN apt-get update && apt-get install -y --no-install-recommends \
    libgl1 \
    libglib2.0-0 \
    libsm6 \
    libxext6 \
    libxrender1 \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY app ./app
COPY run.py .
COPY .env.example .env.example

ENV API_HOST=0.0.0.0
ENV API_PORT=8001

EXPOSE 8001

CMD ["python", "run.py"]
