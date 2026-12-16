FROM python:3.12-slim

WORKDIR /app

COPY booking.py server.py run_container.py ./
COPY web ./web

ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1

EXPOSE 8780

CMD ["python", "run_container.py", "8780"]
