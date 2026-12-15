FROM python:3.12-slim
WORKDIR /opt/agent
COPY agent/requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt && useradd --create-home specialist
COPY agent/main.py agent/agent.py ./
USER specialist
ENV PYTHONUNBUFFERED=1
EXPOSE 8080
CMD ["python", "main.py"]
