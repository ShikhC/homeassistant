FROM python:3.12-alpine

WORKDIR /opt/farm_app

RUN apk add --no-cache jq

COPY requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt

COPY app/ ./app/
COPY run.sh ./run.sh
RUN chmod +x /opt/farm_app/run.sh

VOLUME ["/data"]
EXPOSE 8099

CMD ["/opt/farm_app/run.sh"]
