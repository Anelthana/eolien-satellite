# Image de production : ONNX Runtime sur CPU, sans PyTorch.
FROM python:3.12-slim
# libexpat : requise par rasterio, absente de l'image « slim »
RUN apt-get update && apt-get install -y --no-install-recommends libexpat1 && rm -rf /var/lib/apt/lists/* \
    && useradd --create-home eolien
WORKDIR /app
# Versions figées et vérifiées par empreinte : la même image dans un an donne les mêmes résultats.
COPY requirements.lock ./
RUN pip install --no-cache-dir --require-hashes -r requirements.lock
COPY pyproject.toml README.md LICENSE ./
COPY src ./src
RUN pip install --no-cache-dir --no-deps .
USER eolien
ENTRYPOINT ["eolien"]
CMD ["--help"]
