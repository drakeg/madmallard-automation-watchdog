FROM python:3.13-slim
WORKDIR /app
COPY watchdog.py /app/watchdog.py
COPY scripts/backup.py scripts/scheduled_backup.py scripts/check_backup_freshness.py /app/scripts/
COPY jobs.example.json /app/jobs.example.json
RUN useradd --system --uid 10001 watchdog && mkdir -p /data /outputs && chown watchdog:watchdog /data
USER watchdog
EXPOSE 8765
CMD ["python", "-u", "/app/watchdog.py"]
