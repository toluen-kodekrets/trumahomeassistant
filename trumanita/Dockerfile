FROM ghcr.io/home-assistant/aarch64-base-debian:bookworm

# Debian-basert base med glibc slik at LINsenddirect kan kjøre
RUN apt-get update && apt-get install -y \
    wget \
    ca-certificates \
    libmosquitto1 \
    libssl3 \
    libstdc++6 \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /opt/trumanita

# Last ned Trumanita-binæren + eksempel .env fra GitHub
RUN wget -O LINsenddirect https://raw.githubusercontent.com/vincentgloss/trumanita/2fc6088/LINsenddirect && \
    wget -O .env.example https://raw.githubusercontent.com/vincentgloss/trumanita/2fc6088/.env && \
    chmod +x LINsenddirect

# Kopier startscriptet vårt
COPY run.sh /run.sh
RUN chmod +x /run.sh

# Start add-on
CMD ["/run.sh"]
