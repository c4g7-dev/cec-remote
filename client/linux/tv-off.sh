#!/bin/bash
# tv-off.sh – Turn TV off (called from PC at shutdown)
# Set BANANA_PI_IP to your CEC controller's IP!

BANANA_PI_IP="192.168.x.x"
PORT="5001"

curl -s -X POST "http://${BANANA_PI_IP}:${PORT}/tv/off" \
  --max-time 10 \
  -o /dev/null

echo "[tv-off] TV standby sent to ${BANANA_PI_IP}:${PORT}"
