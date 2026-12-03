# One image for every pipeline step, the plan step and the inference example.
#
#   docker build -f deploy/docker/Dockerfile -t siselector-pipeline .
#   docker run --rm -v "$PWD:/data" siselector-pipeline \
#       python /app/pipeline/run_local.py /app/experiments/smoke.yaml --root /data
FROM python:3.11-slim

RUN apt-get update \
    && apt-get install -y --no-install-recommends ffmpeg \
    && rm -rf /var/lib/apt/lists/*

ENV PYTHONUNBUFFERED=1 \
    TF_CPP_MIN_LOG_LEVEL=2 \
    PIP_NO_CACHE_DIR=1

WORKDIR /app

COPY lib/siselector /tmp/siselector
RUN pip install /tmp/siselector && rm -rf /tmp/siselector

COPY pipeline/requirements.txt pipeline/requirements.txt
RUN pip install -r pipeline/requirements.txt

COPY pipeline pipeline
COPY predict predict
COPY inference inference
COPY tools tools
COPY experiments experiments
