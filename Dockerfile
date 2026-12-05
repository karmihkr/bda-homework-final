FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 MPLCONFIGDIR=/tmp/matplotlib
RUN apt-get update && apt-get install -y --no-install-recommends libgomp1 && rm -rf /var/lib/apt/lists/*
WORKDIR /app
COPY requirements*.txt constraints.txt ./
RUN --mount=type=cache,target=/root/.cache/pip,sharing=locked \
    pip install --timeout 120 --retries 10 pip==26.2.1 && \
    pip install --timeout 120 --retries 10 --resume-retries 10 -r requirements-app.txt
COPY telemetry_failure_modeling.py telemetry_hw.py config.json ./
COPY final_bda ./final_bda
COPY generator ./generator
COPY experiments ./experiments
RUN mkdir -p /app/data /app/outputs
CMD ["python", "-m", "final_bda.pipeline"]
