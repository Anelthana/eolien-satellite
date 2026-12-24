# Image de production : ONNX Runtime sur CPU, sans PyTorch.
FROM python:3.12-slim
RUN useradd --create-home eolien
WORKDIR /app
COPY pyproject.toml README.md ./
COPY src ./src
RUN pip install --no-cache-dir .
USER eolien
ENTRYPOINT ["eolien"]
CMD ["--help"]
