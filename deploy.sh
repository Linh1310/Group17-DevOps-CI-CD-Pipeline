#!/usr/bin/env bash
# =============================================================================
# deploy.sh - Triển khai tự động container lên server Production
#
# Quy trình:
#   1. Pull image + in/kiểm tra digest sha256     4. Health check
#   2. Dừng container cũ (giữ lại để rollback)    5. Thành công -> dọn dẹp
#   3. Chạy container mới                         6. Thất bại -> ROLLBACK + Telegram
#
# Cách dùng:
#   ./deploy.sh              # deploy tag mặc định (IMAGE_TAG trong .env)
#   ./deploy.sh v1.2.0       # deploy tag chỉ định
# =============================================================================
set -Eeuo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ENV_FILE="${ENV_FILE:-$SCRIPT_DIR/.env}"

[[ -f "$ENV_FILE" ]] || { echo "Không tìm thấy $ENV_FILE (copy từ .env.example)" >&2; exit 1; }
set -a; source "$ENV_FILE"; set +a
source "$SCRIPT_DIR/telegram.sh"

# ---------- Cấu hình (có thể ghi đè trong .env) ----------
IMAGE="${IMAGE:?Thiếu IMAGE trong .env}"
TAG="${1:-${IMAGE_TAG:-latest}}"
CONTAINER_NAME="${CONTAINER_NAME:-myapp}"
APP_PORT="${APP_PORT:-8000}"                 # cổng trên host (127.0.0.1)
CONTAINER_PORT="${CONTAINER_PORT:-8000}"     # cổng app lắng nghe trong container
HEALTH_URL="${HEALTH_URL:-http://127.0.0.1:${APP_PORT}/health}"
HEALTH_RETRIES="${HEALTH_RETRIES:-15}"
HEALTH_INTERVAL="${HEALTH_INTERVAL:-2}"
APP_ENV_FILE="${APP_ENV_FILE:-}"             # file env riêng cho app (tùy chọn)
EXPECTED_DIGEST="${EXPECTED_DIGEST:-}"       # nếu đặt: digest sau khi pull phải khớp, sai thì hủy deploy
LOCK_FILE="${LOCK_FILE:-/tmp/${CONTAINER_NAME}-deploy.lock}"
HISTORY_FILE="${HISTORY_FILE:-$SCRIPT_DIR/deploy_history.log}"

FULL_IMAGE="${IMAGE}:${TAG}"
OLD_NAME="${CONTAINER_NAME}_old"
HOST="$(hostname)"
START_TS=$(date +%s)
HAD_OLD=false        # đã đổi tên container cũ thành *_old
NEW_STARTED=false    # đã bắt đầu chạy container mới
FINISHED=false
IMAGE_ID=""
DIGEST=""

log() { echo "[$(date '+%F %T')] $*"; }
elapsed() { echo "$(( $(date +%s) - START_TS ))s"; }
short_digest() { [[ -n "$DIGEST" ]] && echo "${DIGEST:0:19}…" || echo "(không có)"; }

# ---------- Chống chạy deploy song song ----------
exec 200>"$LOCK_FILE"
if ! flock -n 200; then
    log "Đang có một lần deploy khác chạy, thoát."
    tg_send "⚠️ <b>Deploy bị bỏ qua</b>
Server: <code>${HOST}</code>
Lý do: đang có một lần deploy khác chạy."
    exit 1
fi

# ---------- Rollback ----------
rollback() {
    local reason="$1" logs="" rb_status

    # Chỉ xóa container tên $CONTAINER_NAME khi nó là container MỚI do script này tạo.
    if $NEW_STARTED && docker inspect "$CONTAINER_NAME" &>/dev/null; then
        logs="$(docker logs --tail 15 "$CONTAINER_NAME" 2>&1 | tg_escape | tail -c 1500 || true)"
        docker rm -f "$CONTAINER_NAME" &>/dev/null || true
    fi

    if $HAD_OLD; then
        log "Khôi phục container cũ..."
        if docker rename "$OLD_NAME" "$CONTAINER_NAME" &>/dev/null \
           && docker start "$CONTAINER_NAME" &>/dev/null; then
            rb_status="Đã rollback về phiên bản cũ"
        else
            rb_status="ROLLBACK THẤT BẠI, cần can thiệp thủ công!"
        fi
    elif ! $NEW_STARTED && docker inspect "$CONTAINER_NAME" &>/dev/null; then
        # Lỗi xảy ra trước khi thay container: giữ nguyên bản đang chạy
        docker start "$CONTAINER_NAME" &>/dev/null || true
        rb_status="Container cũ vẫn chạy nguyên, không bị ảnh hưởng"
    else
        rb_status="Không có phiên bản cũ để khôi phục"
    fi

    tg_send "❌ <b>DEPLOY THẤT BẠI</b>
Server: <code>${HOST}</code>
Image: <code>${FULL_IMAGE}</code>
Digest: <code>$(short_digest)</code>
Lý do: ${reason}
Kết quả: ${rb_status}
Thời gian: $(elapsed)
<pre>${logs}</pre>"
    log "THẤT BẠI: $reason ($rb_status)"
}

fail() {
    FINISHED=true
    rollback "$1"
    exit 1
}

# Bắt mọi lỗi bất ngờ (lệnh nào đó thoát khác 0)
on_error() {
    local line="$1"
    $FINISHED && return
    FINISHED=true
    rollback "Lỗi không mong đợi tại dòng ${line} của deploy.sh"
    exit 1
}
trap 'on_error $LINENO' ERR

# =============================================================================
log "Bắt đầu deploy ${FULL_IMAGE}"
tg_send "🚀 <b>Bắt đầu deploy</b>
Server: <code>${HOST}</code>
Image: <code>${FULL_IMAGE}</code>"

# 1. Pull image
log "Pull image..."
if ! docker pull "$FULL_IMAGE"; then
    fail "Không pull được image (sai tên/tag, chưa docker login, hoặc mất mạng)"
fi

# 1b. In và kiểm tra digest sha256 của image vừa pull
IMAGE_ID="$(docker image inspect --format '{{.Id}}' "$FULL_IMAGE" 2>/dev/null || true)"
REPO_DIGESTS="$(docker image inspect --format '{{range .RepoDigests}}{{println .}}{{end}}' "$FULL_IMAGE" 2>/dev/null || true)"
DIGEST_LINE="$(grep -F "${IMAGE}@" <<<"$REPO_DIGESTS" | head -n1 || true)"
[[ -n "$DIGEST_LINE" ]] || DIGEST_LINE="$(head -n1 <<<"$REPO_DIGESTS")"
DIGEST="${DIGEST_LINE##*@}"                      # dạng sha256:<64 ký tự hex>

log "Image ID : ${IMAGE_ID:-(không rõ)}"
log "Digest   : ${DIGEST:-(không có, image build local?)}"

if [[ -n "$EXPECTED_DIGEST" ]]; then
    EXPECTED="sha256:${EXPECTED_DIGEST#sha256:}"
    if [[ "$DIGEST" != "$EXPECTED" ]]; then
        log "Digest KHÔNG khớp. Mong đợi: $EXPECTED"
        fail "Digest image không khớp (mong đợi ${EXPECTED:0:19}…, nhận được $(short_digest))"
    fi
    log "Digest khớp với EXPECTED_DIGEST"
fi

# 2. Dừng container cũ (đổi tên để giữ lại cho rollback)
docker rm -f "$OLD_NAME" &>/dev/null || true
if docker inspect "$CONTAINER_NAME" &>/dev/null; then
    log "Dừng container cũ..."
    docker stop "$CONTAINER_NAME" >/dev/null
    docker rename "$CONTAINER_NAME" "$OLD_NAME"
    HAD_OLD=true
fi

# 3. Chạy container mới - bind 127.0.0.1 để không bypass UFW
log "Chạy container mới..."
RUN_ARGS=(-d --name "$CONTAINER_NAME" --restart unless-stopped
          -p "127.0.0.1:${APP_PORT}:${CONTAINER_PORT}")
[[ -n "$APP_ENV_FILE" ]] && RUN_ARGS+=(--env-file "$APP_ENV_FILE")

NEW_STARTED=true
if ! docker run "${RUN_ARGS[@]}" "$FULL_IMAGE" >/dev/null; then
    fail "docker run thất bại (trùng cổng hoặc cấu hình sai)"
fi

# 4. Health check
log "Health check tại ${HEALTH_URL}..."
HEALTHY=false
for ((i = 1; i <= HEALTH_RETRIES; i++)); do
    if ! docker inspect -f '{{.State.Running}}' "$CONTAINER_NAME" 2>/dev/null | grep -q true; then
        fail "Container bị dừng ngay sau khi khởi động (crash)"
    fi
    if curl -fsS -m 5 -o /dev/null "$HEALTH_URL"; then
        HEALTHY=true
        break
    fi
    log "  Lần ${i}/${HEALTH_RETRIES}: chưa sẵn sàng, đợi ${HEALTH_INTERVAL}s..."
    sleep "$HEALTH_INTERVAL"
done
$HEALTHY || fail "Health check thất bại sau $((HEALTH_RETRIES * HEALTH_INTERVAL))s"

# 5. Thành công -> dọn dẹp và ghi lịch sử
FINISHED=true
docker rm -f "$OLD_NAME" &>/dev/null || true
docker image prune -f >/dev/null 2>&1 || true
echo "$(date '+%F %T') | ${FULL_IMAGE} | ${DIGEST:-no-digest} | OK" >> "$HISTORY_FILE" || true

tg_send "✅ <b>DEPLOY THÀNH CÔNG</b>
Server: <code>${HOST}</code>
Image: <code>${FULL_IMAGE}</code>
Digest: <code>$(short_digest)</code>
Thời gian: $(elapsed)
URL: ${HEALTH_URL}"
log "Deploy thành công trong $(elapsed) | digest: ${DIGEST:-không có}"
