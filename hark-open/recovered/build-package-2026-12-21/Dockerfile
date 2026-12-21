FROM python:3.11-slim
WORKDIR /app/hark-open
COPY hark-open/requirements.txt /app/hark-open/requirements.txt
RUN pip install --no-cache-dir -r requirements.txt
COPY hark-open /app/hark-open
ENV HARK_WEB_HOST=0.0.0.0
ENV HARK_WEB_PORT=8787
EXPOSE 8787
CMD ["python3", "main.py", "--web"]
