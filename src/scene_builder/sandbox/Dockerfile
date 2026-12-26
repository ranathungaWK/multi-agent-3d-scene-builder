# The image for the Docker sandbox: Python, build123d and one program, nothing else.
FROM python:3.12-slim
RUN apt-get update && apt-get install -y --no-install-recommends libgl1 libglib2.0-0 libxrender1 libfontconfig1 \
    && rm -rf /var/lib/apt/lists/*
RUN pip install --no-cache-dir build123d==0.15.0
COPY worker.py /worker.py
USER 65534:65534
WORKDIR /job
ENV HOME=/job PYTHONDONTWRITEBYTECODE=1
ENTRYPOINT ["python", "-s", "/worker.py"]
