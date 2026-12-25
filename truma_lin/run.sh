#!/usr/bin/with-contenv bash
# with-contenv exposes SUPERVISOR_TOKEN, used to look up the MQTT broker.
cd /app || exit 1
exec python3 -u -m truma
