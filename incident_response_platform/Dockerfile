FROM python:3.12-slim
WORKDIR /app
COPY incident_response_platform /app/incident_response_platform
ENV PYTHONUNBUFFERED=1
EXPOSE 8000 8001
CMD ["python","-m","incident_response_platform.dashboard"]
