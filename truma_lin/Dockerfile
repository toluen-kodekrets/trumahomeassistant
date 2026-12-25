FROM ghcr.io/home-assistant/aarch64-base-debian:bookworm

RUN apt-get update \
    && apt-get install -y --no-install-recommends python3 python3-serial python3-paho-mqtt \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app
COPY truma ./truma
COPY run.sh /run.sh
RUN chmod +x /run.sh

CMD ["/run.sh"]
