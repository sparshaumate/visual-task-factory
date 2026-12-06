FROM python:3.12-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY . .
# Full offline demo: generate -> validate -> mutation-test -> oracle/nop baselines.
# Add -e ANTHROPIC_API_KEY=... to also evaluate a real model.
CMD ["bash", "run_demo.sh"]
