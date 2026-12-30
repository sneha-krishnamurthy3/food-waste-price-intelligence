# Container image for the dashboard (works on Hugging Face Spaces, Render, Railway, Fly.io, ...).
# Hugging Face Spaces: create a Docker Space, push this repo, and it listens on port 7860.
FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1

WORKDIR /app

COPY requirements.txt .
RUN pip install -r requirements.txt

COPY . .

# Streamlit serves on 7860 (the port Hugging Face Spaces expects).
EXPOSE 7860
CMD ["streamlit", "run", "app.py", "--server.port=7860", "--server.address=0.0.0.0", "--server.headless=true", "--browser.gatherUsageStats=false"]
