#!/bin/sh -e

# First, run certificate fetch if IPADDRESS is set
if [ -n "${IPADDRESS}" ]; then
    cd /stremio
    FETCH_STATUS=0
    node certificate.js --action fetch || FETCH_STATUS=$?

    if [ "${FETCH_STATUS}" -eq 0 ] && [ -f "/stremio/certificates.pem" ]; then
        echo "[cert] Certificate fetched successfully"
        # If IPADDRESS is 0-0-0-0, read the detected IP from file
        if [ "${IPADDRESS}" = "0-0-0-0" ] && [ -f "/stremio/detected-ip.txt" ]; then
            RESOLVED_IP=$(cat /stremio/detected-ip.txt)
        else
            RESOLVED_IP="${IPADDRESS}"
        fi
        # Add /etc/hosts entry so the *.stremio.rocks domain resolves
        IP_DOMAIN=$(echo "${RESOLVED_IP}" | sed 's/\./-/g')
        echo "${RESOLVED_IP} ${IP_DOMAIN}.519b6502d940.stremio.rocks" >> /etc/hosts
        # Load the cert into the config (non-fatal: fall back to HTTP only if load fails)
        mkdir -p /root/.stremio-server || true
        if node certificate.js --action load --pem-path "/stremio/certificates.pem" --domain "${IP_DOMAIN}.519b6502d940.stremio.rocks" --json-path "/root/.stremio-server/httpsCert.json"; then
            echo "[cert] Certificate information saved to /root/.stremio-server/httpsCert.json"
        else
            echo "[cert] Certificate load failed — falling back to HTTP only"
        fi
    else
        echo "[cert] Failed to fetch certificate — falling back to HTTP only"
    fi
fi

# Start the Stremio server in the background
cd /stremio
node --no-deprecation server.js &
SERVER_PID=$!

# Wait for the server to be ready on port 11470
for i in $(seq 1 30); do
    if curl -s --max-time 1 http://127.0.0.1:11470/ > /dev/null 2>&1; then
        break
    fi
    sleep 1
done

# Run HTTPS endpoint check driven by IPADDRESS
if [ -n "${IPADDRESS}" ]; then
    /stremio/check-https.sh || true
fi

# Wait for server process to exit
wait $SERVER_PID 2>/dev/null || true