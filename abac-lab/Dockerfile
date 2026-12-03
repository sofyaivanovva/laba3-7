FROM python:3.12-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
RUN useradd --create-home student
COPY app.py policy.py vault_client.py messaging.py consumer.py ./
COPY templates ./templates
COPY static ./static
USER student
EXPOSE 5000
CMD ["flask", "--app", "app:create_app", "run", "--host=0.0.0.0"]
