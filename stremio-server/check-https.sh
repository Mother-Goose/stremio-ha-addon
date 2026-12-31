#!/bin/sh
# Check the HTTPS endpoint using the IPADDRESS from add-on config.
# The IP comes from the add-on's IPADDRESS option (env var), not a hardcoded value.
#
# Usage: IPADDRESS=<ip> ./check-https.sh
#
# Exits 0 and prints SUCCESS if the endpoint returns the expected JSON,
# otherwise exits 1 and prints the raw response.

IPADDRESS="${IPADDRESS:-}"
if [ -z "$IPADDRESS" ]; then
    echo "[check-https] IPADDRESS not set, skipping" >&2
    exit 1
fi

CHECK_URL="http://127.0.0.1:11470/get-https?ipAddress=${IPADDRESS}"
if [ -n "${AUTHKEY:-}" ]; then
    CHECK_URL="${CHECK_URL}&authKey=${AUTHKEY}"
fi
echo "[check-https] GET ${CHECK_URL}"

RESP=$(curl -s --max-time 15 "$CHECK_URL")
CURL_STATUS=$?
if [ "$CURL_STATUS" -ne 0 ]; then
    echo "[check-https] FAILED: curl error contacting endpoint (exit $CURL_STATUS)" >&2
    exit 1
fi

# Expect: {"ipAddress":"<IPADDRESS>","domain":"<ip-with-dashes>.519b6502d940.stremio.rocks","port":12470}
echo "$RESP" | grep -q "\"ipAddress\":\"${IPADDRESS}\"" \
    && echo "$RESP" | grep -q '"port":12470' \
    && echo "$RESP" | grep -q '\.519b6502d940\.stremio\.rocks' \
    && { echo "[check-https] SUCCESS: HTTPS endpoint responding for ${IPADDRESS}"; echo "$RESP"; exit 0; }

echo "[check-https] FAILED: unexpected response:" >&2
echo "$RESP" >&2
exit 1
