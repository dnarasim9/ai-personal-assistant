FROM python:3.12-slim

WORKDIR /app

# System dependencies
RUN apt-get update && apt-get install -y --no-install-recommends \
    gcc \
    && rm -rf /var/lib/apt/lists/*

# Install Python dependencies
COPY pyproject.toml .
RUN pip install --no-cache-dir .

# Copy application
COPY grogu/ grogu/

# Non-root user
RUN useradd --create-home grogu
USER grogu

EXPOSE 8000

CMD ["uvicorn", "grogu.main:app", "--host", "0.0.0.0", "--port", "8000"]
