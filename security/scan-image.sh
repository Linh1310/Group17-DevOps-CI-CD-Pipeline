
#!/usr/bin/env bash
set -euo pipefail

IMAGE="${1:-group17-vku-task-manager:secure-v2}"
OFFLINE="${TRIVY_OFFLINE:-false}"

PROJECT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
REPORT_DIR="$PROJECT_DIR/security/reports"

TIMESTAMP=$(date +%Y%m%d-%H%M%S)
SAFE_IMAGE=$(echo "$IMAGE" | tr -c 'a-zA-Z0-9._-' '_' | sed 's/_$//')

REPORT_NAME="${SAFE_IMAGE}-${TIMESTAMP}.json"
REPORT_FILE="$REPORT_DIR/$REPORT_NAME"

EXTRA_ARGS=()

case "$OFFLINE" in
    true)
        EXTRA_ARGS+=(--skip-db-update --offline-scan)
        ;;
    false)
        ;;
    *)
        echo "ERROR: TRIVY_OFFLINE must be true or false"
        exit 2
        ;;
esac

mkdir -p "$REPORT_DIR"

echo "=== GROUP 17 TRIVY SECURITY SCAN ==="
echo "Image: $IMAGE"
echo "Offline mode: $OFFLINE"
echo "Report: $REPORT_FILE"

if ! sudo docker run --rm \
    -v /var/run/docker.sock:/var/run/docker.sock \
    -v trivy-cache:/root/.cache \
    -v "$REPORT_DIR:/reports" \
    aquasec/trivy:0.76.2 image \
    --scanners vuln \
    --severity HIGH,CRITICAL \
    --format json \
    --output "/reports/$REPORT_NAME" \
    --exit-code 0 \
    --timeout 15m \
    --skip-version-check \
    "${EXTRA_ARGS[@]}" \
    "$IMAGE"
then
    echo "SECURITY GATE: ERROR - Scan execution failed"
    exit 2
fi

if [ ! -s "$REPORT_FILE" ]; then
    echo "ERROR: Report file is missing or empty"
    exit 2
fi

if ! jq -e '(.Results | type) == "array"' "$REPORT_FILE" > /dev/null; then
    echo "ERROR: Invalid scan report"
    exit 2
fi

HIGH=$(jq '
    [.Results[]?.Vulnerabilities[]?
    | select(.Severity == "HIGH")]
    | length
' "$REPORT_FILE")

CRITICAL=$(jq '
    [.Results[]?.Vulnerabilities[]?
    | select(.Severity == "CRITICAL")]
    | length
' "$REPORT_FILE")

COUNT=$((HIGH + CRITICAL))

echo "=== VULNERABILITY SUMMARY ==="
echo "HIGH: $HIGH"
echo "CRITICAL: $CRITICAL"
echo "TOTAL: $COUNT"
echo "Report saved: $REPORT_FILE"

if [ "$COUNT" -gt 0 ]; then
    echo "SECURITY GATE: FAIL ($COUNT vulnerabilities)"
    exit 1
fi

echo "SECURITY GATE: PASS"
exit 0
