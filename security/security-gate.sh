
#!/usr/bin/env bash
set -euo pipefail

IMAGE="${1:-group17-vku-task-manager:secure-v2}"
OFFLINE="${TRIVY_OFFLINE:-false}"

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

echo "=== GROUP 17 SECURITY GATE ==="
echo "Scanning image: $IMAGE"
echo "Offline mode: $OFFLINE"

if sudo docker run --rm \
    -v /var/run/docker.sock:/var/run/docker.sock \
    -v trivy-cache:/root/.cache \
    aquasec/trivy:0.76.2 image \
    --scanners vuln \
    --severity HIGH,CRITICAL \
    --exit-code 10 \
    --timeout 15m \
    --skip-version-check \
    "${EXTRA_ARGS[@]}" \
    "$IMAGE"
then
    echo "SECURITY GATE: PASS"
    exit 0
else
    RESULT=$?

    if [ "$RESULT" -eq 10 ]; then
        echo "SECURITY GATE: FAIL - HIGH/CRITICAL vulnerabilities detected"
        exit 1
    else
        echo "SECURITY GATE: ERROR - Scan execution failed"
        exit 2
    fi
fi
