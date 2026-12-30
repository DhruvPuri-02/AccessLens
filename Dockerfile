FROM python:3.12-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY defense.py migrate.py identity.py models.py anomaly.py MODEL-CARD.md reporting.py POWER-BI.md measures.dax audit_report.py test_project.py main.py *.sql ./
COPY static static
USER 10001
CMD ["python","-m","uvicorn","main:api","--host","0.0.0.0","--port","8000","--no-proxy-headers","--no-access-log"]
