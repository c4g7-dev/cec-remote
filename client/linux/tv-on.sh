#!/bin/bash
# tv-on.sh – Turn TV on (called from PC at boot)
# Set BANANA_PI_IP to your CEC controller's IP!

BANANA_PI_IP="192.168.x.x"
PORT="5001"

curl -s -X POST "http://${BANANA_PI_IP}:${PORT}/tv/on" \
  --max-time 10 \
  --retry 3 \
  --retry-delay 2 \
  -o /dev/null

echo "[tv-on] TV power on sent to ${BANANA_PI_IP}:${PORT}"
