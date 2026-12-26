# The image for the Docker sandbox: Python, build123d and one program, nothing else.
FROM ubuntu:24.04
RUN apt-get update && apt-get install -y --no-install-recommends \
        python3 python3-pip libgl1 libx11-6 libexpat1 libfontconfig1 \
    && rm -rf /var/lib/apt/lists/*
RUN pip install --no-cache-dir --break-system-packages build123d==0.15.0
COPY worker.py /worker.py
USER 65534:65534
WORKDIR /job
ENV HOME=/job PYTHONDONTWRITEBYTECODE=1
ENTRYPOINT ["python3", "-s", "/worker.py"]
