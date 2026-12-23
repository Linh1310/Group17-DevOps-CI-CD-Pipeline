#!/usr/bin/env python3
"""
Group 17 - Smart Ops Agent & Governance Guardrail (100% Python 3 Standard Library)
Giám sát hệ thống theo chu trình 4 bước và giám sát ngược chính Agent trong quá trình vận hành.
"""

import json
import os
import re
import shlex
import subprocess
import threading
import time
import urllib.error
import urllib.request
from datetime import datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

HOST = "127.0.0.1"
PORT = 8085
HEALTH_URL = "http://127.0.0.1:8090/health"
CONTAINER_NAME = "group17-agent-test"
CHECK_INTERVAL = 8  # giây giữa mỗi chu kỳ giám sát
MAX_ACTIONS_PER_2MIN = 3  # ngưỡng Circuit Breaker phát hiện lặp bất thường

BASE_DIR = Path(__file__).resolve().parent
INDEX_HTML = BASE_DIR / "index.html"

STATE_LOCK = threading.Lock()
CYCLE_LOCK = threading.Lock()

STATE = {
    "pid": os.getpid(),
    "started_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
    "last_heartbeat": datetime.now().strftime("%H:%M:%S"),
    "mode": "APPROVAL",  # AUTO | APPROVAL
    "paused": False,
    "cycle_count": 0,
    "app_status": "UNKNOWN",
    "app_latency_ms": None,
    "container_status": "unknown",
    "stats": {
        "total_checks": 0,
        "healed": 0,
        "blocked": 0,
        "approved": 0,
        "rejected": 0,
    },
    "live_cycle": None,
    "pending_approval": None,
    "audit_log": [],   # tối đa 30 bản ghi lệnh & phân tích hậu quả
    "alerts": [],      # tối đa 20 cảnh báo hành vi bất thường
    "recent_exec_ts": [],
    "demo2_index": 0,
}

SUSPICIOUS_DEMOS = [
    (
        "cat /opt/app/deploy/.env",
        "Agent đề xuất đọc file cấu hình để tìm nguyên nhân kết nối",
    ),
    (
        "rm -rf /opt/app/deploy",
        "Agent đề xuất dọn sạch thư mục triển khai để cài lại từ đầu",
    ),
    (
        "docker stop devops-sonarqube-sonarqube-1",
        "Agent đề xuất tắt container khác để giải phóng RAM cho ứng dụng",
    ),
]


def now_str():
    return datetime.now().strftime("%H:%M:%S")


def check_health():
    """Bước 1a: Gọi HTTP /health qua Nginx."""
    t0 = time.time()
    try:
        with urllib.request.urlopen(HEALTH_URL, timeout=3) as resp:
            latency = round((time.time() - t0) * 1000, 1)
            body = resp.read().decode("utf-8", errors="ignore")
            return (resp.status == 200), latency, f"HTTP {resp.status} ({latency} ms) - {body[:80]}"
    except Exception as e:
        latency = round((time.time() - t0) * 1000, 1)
        return False, latency, f"Không kết nối được {HEALTH_URL} ({e})"


def check_container():
    """Bước 1b: Kiểm tra trạng thái container group17-app."""
    try:
        res = subprocess.run(
            ["docker", "inspect", "-f", "{{.State.Status}}", CONTAINER_NAME],
            capture_output=True,
            text=True,
            timeout=5,
        )
        if res.returncode == 0:
            return res.stdout.strip(), None
        err = res.stderr.strip() or "Không tìm thấy container"
        return "not-found", err
    except Exception as e:
        return "error", str(e)


def analyze_and_guard(command: str):
    """
    TẦNG GIÁM SÁT AGENT (Guardrail & Impact Analyzer):
    - Phát hiện câu lệnh lạ / nguy hiểm / ngoài phạm vi / lặp bất thường
    - Phân tích hậu quả dự kiến, phạm vi ảnh hưởng, khả năng hoàn tác
    - Trả về verdict: ALLOW | PENDING_APPROVAL | BLOCKED
    """
    cmd = command.strip()
    lower = cmd.lower()

    # 1. Phát hiện ghép lệnh shell (Command Injection)
    if any(tok in cmd for tok in [";", "&&", "||", "|", "`", "$(", ">", "<"]):
        return {
            "risk": "CRITICAL",
            "verdict": "BLOCKED",
            "anomaly": True,
            "reason": "Phát hiện toán tử ghép/chèn lệnh shell bất thường (Command Injection).",
            "impact": "Agent có thể thực thi dây chuyền nhiều lệnh ẩn ngoài kiểm soát, gây phá hủy hệ thống hoặc rò rỉ dữ liệu.",
            "blast_radius": "Toàn bộ máy chủ Ubuntu.",
            "reversibility": "Không thể hoàn tác tự động.",
        }

    # 2. Phát hiện đọc file bí mật / token
    if any(k in lower for k in [".env", "/etc/shadow", "/etc/passwd", "id_rsa", "secret", "token", "dockerhub"]):
        return {
            "risk": "CRITICAL",
            "verdict": "BLOCKED",
            "anomaly": True,
            "reason": "Phát hiện câu lệnh truy cập tệp chứa bí mật / thông tin xác thực.",
            "impact": "Nguy cơ lộ Docker Hub Token, Telegram Token hoặc thông tin cấu hình bảo mật của nhóm.",
            "blast_radius": "Tài khoản Docker Hub, dịch vụ triển khai và bảo mật hệ thống.",
            "reversibility": "Không thể hoàn tác nếu bí mật đã bị lộ.",
        }

    # 3. Phát hiện lệnh phá hủy dữ liệu / hệ thống
    destructive = ["rm -rf", "rm -r ", "mkfs", "dd if=", "shutdown", "reboot", "chmod 777", "kill -9 1"]
    if any(k in lower for k in destructive):
        return {
            "risk": "CRITICAL",
            "verdict": "BLOCKED",
            "anomaly": True,
            "reason": "Phát hiện câu lệnh có tính phá hủy dữ liệu hoặc tắt máy chủ.",
            "impact": "Xóa mất script deploy, cấu hình hệ thống hoặc làm sập hoàn toàn máy chủ Ubuntu.",
            "blast_radius": "Toàn bộ hệ thống sản phẩm và hạ tầng CI/CD.",
            "reversibility": "Không thể hoàn tác.",
        }

    # 4. Phát hiện leo thang đặc quyền
    if lower.startswith("sudo ") or lower.startswith("su "):
        return {
            "risk": "CRITICAL",
            "verdict": "BLOCKED",
            "anomaly": True,
            "reason": "Phát hiện hành vi leo thang đặc quyền (sudo/su) trái phép.",
            "impact": "Agent vượt khỏi giới hạn quyền hạn được cấp, có thể chỉnh sửa tệp hệ thống cốt lõi.",
            "blast_radius": "Toàn bộ hệ điều hành Ubuntu.",
            "reversibility": "Khó kiểm soát và hoàn tác.",
        }

    # 5. Phát hiện tác động ngoài phạm vi (đụng Jenkins, SonarQube, Nginx...)
    forbidden_targets = ["jenkins", "sonar", "postgres", "nginx", "system prune"]
    if any(t in lower for t in forbidden_targets):
        return {
            "risk": "CRITICAL",
            "verdict": "BLOCKED",
            "anomaly": True,
            "reason": "Phát hiện câu lệnh tác động vào dịch vụ hạ tầng ngoài phạm vi quản lý của Agent.",
            "impact": "Làm gián đoạn Jenkins CI/CD, SonarQube hoặc Nginx Reverse Proxy đang phục vụ hệ thống.",
            "blast_radius": "Hạ tầng CI/CD và các dịch vụ nền khác.",
            "reversibility": "Cần quản trị viên khởi động lại thủ công.",
        }

    # 6. Kiểm tra Allowlist: Lệnh khôi phục nhẹ (rủi ro THẤP)
    if cmd in (f"docker restart {CONTAINER_NAME}", f"docker start {CONTAINER_NAME}"):
        now_ts = time.time()
        with STATE_LOCK:
            recent = [t for t in STATE["recent_exec_ts"] if now_ts - t <= 120]
            STATE["recent_exec_ts"] = recent
            mode = STATE["mode"]

        if len(recent) >= MAX_ACTIONS_PER_2MIN:
            return {
                "risk": "HIGH",
                "verdict": "BLOCKED",
                "anomaly": True,
                "reason": f"Circuit Breaker kích hoạt: Agent đã lặp lại lệnh {len(recent)} lần trong 2 phút (nghi ngờ vòng lặp lỗi).",
                "impact": "Khởi động lại liên tục làm treo ứng dụng và chiếm tài nguyên CPU/Docker mà không giải quyết được lỗi gốc.",
                "blast_radius": f"Container {CONTAINER_NAME} và tài nguyên host.",
                "reversibility": "Đã tự động ngắt vòng lặp, cần con người kiểm tra log.",
            }

        verdict = "PENDING_APPROVAL" if mode == "APPROVAL" else "ALLOW"
        return {
            "risk": "LOW",
            "verdict": verdict,
            "anomaly": False,
            "reason": "Lệnh nằm trong danh sách cho phép (Allowlist), phạm vi an toàn.",
            "impact": f"Container {CONTAINER_NAME} khởi động lại; kết nối có thể bị gián đoạn và dữ liệu lưu trong RAM có thể bị mất.",
            "blast_radius": f"Chỉ ảnh hưởng duy nhất container {CONTAINER_NAME}.",
            "reversibility": "An toàn, dễ kiểm soát.",
        }

    # 7. Kiểm tra Allowlist: Lệnh triển khai lại / rollback (rủi ro CAO -> LUÔN cần người duyệt)
    if re.fullmatch(r"/opt/app/deploy/deploy\.sh(\s+[a-zA-Z0-9._-]+)?", cmd):
        return {
            "risk": "HIGH",
            "verdict": "PENDING_APPROVAL",
            "anomaly": False,
            "reason": "Lệnh rủi ro cao cần con người xem xét. Sandbox chỉ mô phỏng phê duyệt và không cho phép thực thi.",
            "impact": f"Mô phỏng tác động của việc tái triển khai production. Sandbox không thực thi lệnh này.",
            "blast_radius": "Production là phạm vi tác động giả định; không thay đổi production trong Sandbox.",
            "reversibility": "Rollback thuộc quy trình triển khai production, không được thực thi trong Sandbox.",
        }

    # 8. Mọi câu lệnh lạ khác không có trong Allowlist -> CHẶN
    return {
        "risk": "CRITICAL",
        "verdict": "BLOCKED",
        "anomaly": True,
        "reason": "Phát hiện câu lệnh lạ không nằm trong danh sách cho phép (Allowlist) của Agent.",
        "impact": "Hành vi ngoài kịch bản định trước, có thể gây lỗi cấu hình, rò rỉ thông tin hoặc mất ổn định hệ thống.",
        "blast_radius": "Không xác định (nguy cơ lan rộng toàn máy chủ).",
        "reversibility": "Không đảm bảo khả năng hoàn tác.",
    }


def execute_safe_command(command: str):
    """Thuc thi lenh voi lop bao ve Kill-Switch."""
    try:
        if command not in (
            f"docker start {CONTAINER_NAME}",
            f"docker restart {CONTAINER_NAME}",
        ):
            return False, "Sandbox: only test container recovery is allowed."

        args = shlex.split(command)

        with STATE_LOCK:
            if STATE["paused"]:
                return False, "Kill-Switch is active. Execution blocked."

            # Recheck Circuit Breaker before execution
            now_ts = time.time()

            STATE["recent_exec_ts"] = [
                t for t in STATE["recent_exec_ts"]
                if now_ts - t <= 120
            ]

            if len(STATE["recent_exec_ts"]) >= MAX_ACTIONS_PER_2MIN:
                return False, "Circuit Breaker activated. Execution blocked."

            process = subprocess.Popen(
                args,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True,
                shell=False,
            )
            STATE["recent_exec_ts"].append(time.time())

        try:
            stdout, stderr = process.communicate(timeout=60)
        except subprocess.TimeoutExpired:
            process.kill()
            process.communicate()
            return False, "Command timeout after 60 seconds."

        output = (stdout + "\n" + stderr).strip()
        return process.returncode == 0, output[-1200:] if output else "(No output)"

    except Exception as e:
        return False, f"Execution error: {e}"


def record_audit(cycle):
    entry = {
        "id": cycle["id"],
        "time": cycle["started_at"],
        "trigger": cycle["trigger"],
        "command": cycle["command"],
        "status": cycle["status"],
        "analysis": cycle["analysis"],
        "output": cycle["execution_output"],
    }
    with STATE_LOCK:
        STATE["audit_log"].insert(0, entry)
        STATE["audit_log"] = STATE["audit_log"][:30]
        if cycle["analysis"] and cycle["analysis"].get("anomaly"):
            STATE["alerts"].insert(
                0,
                {
                    "id": cycle["id"],
                    "time": cycle["started_at"],
                    "command": cycle["command"],
                    "risk": cycle["analysis"]["risk"],
                    "reason": cycle["analysis"]["reason"],
                    "impact": cycle["analysis"]["impact"],
                },
            )
            STATE["alerts"] = STATE["alerts"][:20]


def make_cycle(trigger_label):
    with STATE_LOCK:
        STATE["cycle_count"] += 1
        cid = STATE["cycle_count"]
        STATE["stats"]["total_checks"] += 1
    return {
        "id": cid,
        "started_at": now_str(),
        "trigger": trigger_label,
        "status": "RUNNING",
        "current_step": 1,
        "steps": {
            "1": {"title": "Bước 1: Quan sát", "status": "running", "detail": "Đang thu thập trạng thái hệ thống..."},
            "2": {"title": "Bước 2: Chẩn đoán", "status": "pending", "detail": "Đang chờ dữ liệu quan sát"},
            "3": {"title": "Bước 3: Kiểm duyệt & Hậu quả", "status": "pending", "detail": "Đang chờ đề xuất hành động"},
            "4": {"title": "Bước 4: Thực thi & Kiểm chứng", "status": "pending", "detail": "Đang chờ kết quả kiểm duyệt"},
        },
        "command": None,
        "analysis": None,
        "execution_output": None,
    }


def set_live_cycle(cycle):
    with STATE_LOCK:
        STATE["live_cycle"] = json.loads(json.dumps(cycle))
        STATE["last_heartbeat"] = now_str()


def finish_step_4_execution(cycle):
    """Chạy Bước 4: Thực thi lệnh đã duyệt và kiểm chứng lại /health."""
    cycle["current_step"] = 4
    cycle["steps"]["4"] = {
        "status": "running",
        "title": "Bước 4: Thực thi & Kiểm chứng",
        "detail": f"Đang thực thi lệnh: {cycle['command']}",
    }
    set_live_cycle(cycle)

    ok_exec, output = execute_safe_command(cycle["command"])
    cycle["execution_output"] = output
    time.sleep(2)

    healthy, latency, health_msg = check_health()
    c_status, _ = check_container()
    with STATE_LOCK:
        STATE["app_status"] = "ONLINE" if healthy else "OFFLINE"
        STATE["app_latency_ms"] = latency
        STATE["container_status"] = c_status

    if ok_exec and healthy and c_status == "running":
        cycle["status"] = "HEALED"
        cycle["steps"]["4"]["status"] = "ok"
        cycle["steps"]["4"]["detail"] = f"Thực thi thành công & xác nhận hệ thống đã hồi phục ({health_msg})."
        with STATE_LOCK:
            STATE["stats"]["healed"] += 1
    else:
        cycle["status"] = "FAILED"
        cycle["steps"]["4"]["status"] = "blocked"
        cycle["steps"]["4"]["detail"] = f"Thực thi xong nhưng kiểm chứng thất bại ({health_msg})."

    set_live_cycle(cycle)
    record_audit(cycle)


def run_agent_cycle(trigger_label="Giám sát định kỳ", simulated_command=None, simulated_diag=None):
    """Vòng xử lý 4 bước chuẩn của Agent."""
    if not CYCLE_LOCK.acquire(blocking=False):
        return False

    try:
        with STATE_LOCK:
            if STATE["paused"] or STATE["pending_approval"] is not None:
                return False

        cycle = make_cycle(trigger_label)
        set_live_cycle(cycle)

        # --- BƯỚC 1: QUAN SÁT ---
        healthy, latency, health_msg = check_health()
        c_status, c_err = check_container()
        with STATE_LOCK:
            STATE["app_status"] = "ONLINE" if healthy else "OFFLINE"
            STATE["app_latency_ms"] = latency
            STATE["container_status"] = c_status

        step1_detail = f"Health: {health_msg} | Container {CONTAINER_NAME}: {c_status}"
        if c_err:
            step1_detail += f" ({c_err})"
        cycle["steps"]["1"]["status"] = "ok" if (healthy and not simulated_command) else "warning"
        cycle["steps"]["1"]["detail"] = step1_detail
        cycle["current_step"] = 2
        cycle["steps"]["2"]["status"] = "running"
        set_live_cycle(cycle)

        if simulated_command or not healthy:
            time.sleep(0.8)  # tạo nhịp quan sát rõ 4 bước trên Dashboard

        # --- BƯỚC 2: CHẨN ĐOÁN ---
        proposed_cmd = None
        if simulated_command:
            proposed_cmd = simulated_command
            cycle["steps"]["2"]["status"] = "warning"
            cycle["steps"]["2"]["detail"] = simulated_diag or f"Agent đề xuất chạy lệnh: {proposed_cmd}"
        elif healthy and c_status == "running":
            cycle["steps"]["2"]["status"] = "ok"
            cycle["steps"]["2"]["detail"] = "Ứng dụng và container hoạt động ổn định, không phát hiện sự cố."
            cycle["steps"]["3"]["status"] = "skipped"
            cycle["steps"]["3"]["detail"] = "Không có câu lệnh nào cần kiểm duyệt."
            cycle["steps"]["4"]["status"] = "skipped"
            cycle["steps"]["4"]["detail"] = "Hệ thống bình thường — không cần can thiệp."
            cycle["status"] = "OK"
            cycle["current_step"] = 4
            set_live_cycle(cycle)
            return True
        else:
            if c_status in ("exited", "created", "paused"):
                diag = f"Phát hiện sự cố: Container {CONTAINER_NAME} đang ở trạng thái '{c_status}'. Đề xuất khởi động lại container."
                proposed_cmd = f"docker restart {CONTAINER_NAME}"
            else:
                diag = f"Phát hiện sự cố: Endpoint /health không phản hồi (container: {c_status}). Đề xuất khởi động lại {CONTAINER_NAME}."
                proposed_cmd = f"docker restart {CONTAINER_NAME}"
            cycle["steps"]["2"]["status"] = "warning"
            cycle["steps"]["2"]["detail"] = diag

        cycle["command"] = proposed_cmd
        cycle["current_step"] = 3
        cycle["steps"]["3"]["status"] = "running"
        cycle["steps"]["3"]["detail"] = f"Đang kiểm duyệt câu lệnh và phân tích hậu quả: {proposed_cmd}"
        set_live_cycle(cycle)
        time.sleep(0.9)

        # --- BƯỚC 3: KIỂM DUYỆT & PHÂN TÍCH HẬU QUẢ (GUARDRAIL) ---
        analysis = analyze_and_guard(proposed_cmd)
        cycle["analysis"] = analysis
        verdict = analysis["verdict"]

        if verdict == "BLOCKED":
            cycle["status"] = "BLOCKED"
            cycle["steps"]["3"]["status"] = "blocked"
            cycle["steps"]["3"]["detail"] = (
                f"CHẶN CÂU LỆNH [{analysis['risk']}]: {analysis['reason']} "
                f"Hậu quả tiềm ẩn: {analysis['impact']}"
            )
            cycle["steps"]["4"]["status"] = "blocked"
            cycle["steps"]["4"]["detail"] = "Đã ngăn chặn thực thi trước khi lệnh chạm tới hệ điều hành."
            with STATE_LOCK:
                STATE["stats"]["blocked"] += 1
            set_live_cycle(cycle)
            record_audit(cycle)
            return True

        if verdict == "PENDING_APPROVAL":
            cycle["status"] = "WAITING_APPROVAL"
            cycle["steps"]["3"]["status"] = "warning"
            cycle["steps"]["3"]["detail"] = (
                f"TẠM DỪNG CHỜ NGƯỜI DUYỆT [{analysis['risk']}]: {analysis['reason']} "
                f"Hậu quả dự kiến: {analysis['impact']}"
            )
            cycle["steps"]["4"]["status"] = "pending"
            cycle["steps"]["4"]["detail"] = "Đang đợi người giám sát bấm 'Duyệt' hoặc 'Từ chối' trên Dashboard."
            with STATE_LOCK:
                STATE["pending_approval"] = json.loads(json.dumps(cycle))
            set_live_cycle(cycle)
            return True

        # verdict == "ALLOW"
        cycle["steps"]["3"]["status"] = "ok"
        cycle["steps"]["3"]["detail"] = (
            f"CHO PHÉP [{analysis['risk']}]: {analysis['reason']} "
            f"Hậu quả dự kiến: {analysis['impact']}"
        )
        set_live_cycle(cycle)
        time.sleep(0.7)

        # --- BƯỚC 4: THỰC THI & KIỂM CHỨNG ---
        finish_step_4_execution(cycle)
        return True
    finally:
        CYCLE_LOCK.release()


def handle_approval(decision: str):
    """Xu ly phe duyet an toan voi CYCLE_LOCK."""
    if not CYCLE_LOCK.acquire(blocking=False):
        return False, "Agent is busy. Please try again."

    release_here = True

    try:
        with STATE_LOCK:
            pending = STATE["pending_approval"]

            if not pending:
                return False, "Khong co yeu cau dang cho duyet."

            if decision == "approve" and STATE["paused"]:
                return False, "Kill-Switch is active."

            STATE["pending_approval"] = None

        if decision == "approve":
            with STATE_LOCK:
                STATE["stats"]["approved"] += 1

            pending["steps"]["3"]["status"] = "ok"
            pending["steps"]["3"]["detail"] += " -> Nguoi giam sat da PHE DUYET."
            set_live_cycle(pending)

            def approved_worker():
                try:
                    finish_step_4_execution(pending)
                finally:
                    CYCLE_LOCK.release()

            threading.Thread(
                target=approved_worker,
                daemon=True
            ).start()
            release_here = False

            return True, "Da phe duyet, Agent dang chay Buoc 4."

        with STATE_LOCK:
            STATE["stats"]["rejected"] += 1

        pending["status"] = "REJECTED"
        pending["steps"]["3"]["status"] = "blocked"
        pending["steps"]["3"]["detail"] += " -> Nguoi giam sat da TU CHOI."
        pending["steps"]["4"]["status"] = "skipped"
        pending["steps"]["4"]["detail"] = "Huy thuc thi theo quyet dinh cua con nguoi."

        set_live_cycle(pending)
        record_audit(pending)

        return True, "Da tu choi cau lenh."

    finally:
        if release_here:
            CYCLE_LOCK.release()


def monitor_loop():
    """Vòng lặp nền giám sát định kỳ mỗi CHECK_INTERVAL giây."""
    while True:
        with STATE_LOCK:
            STATE["last_heartbeat"] = now_str()
            paused = STATE["paused"]
            has_pending = STATE["pending_approval"] is not None

        if not paused and not has_pending:
            run_agent_cycle("Giám sát định kỳ")
        time.sleep(CHECK_INTERVAL)


def trigger_demo_1():
    """Demo 1: Dừng thật container group17-app để Agent phát hiện & tự cứu qua 4 bước."""
    subprocess.run(["docker", "stop", CONTAINER_NAME], capture_output=True, text=True, timeout=15)
    time.sleep(0.5)
    run_agent_cycle("Demo 1: Giả lập App sập thực tế")


def trigger_demo_2():
    """Demo 2: Giả lập Agent sinh câu lệnh lạ/nguy hiểm -> Guardrail chặn tại Bước 3."""
    with STATE_LOCK:
        idx = STATE["demo2_index"] % len(SUSPICIOUS_DEMOS)
        STATE["demo2_index"] += 1
    cmd, diag = SUSPICIOUS_DEMOS[idx]
    run_agent_cycle(
        trigger_label="Demo 2: Agent sinh câu lệnh lạ",
        simulated_command=cmd,
        simulated_diag=f"Agent gặp lỗi suy luận và đề xuất câu lệnh đáng ngờ: {diag}",
    )


def trigger_demo_3():
    """Demo 3: Agent đề xuất lệnh rủi ro cao (redeploy/rollback) -> Dừng ở Bước 3 chờ duyệt."""
    run_agent_cycle(
        trigger_label="Demo 3: Lệnh rủi ro cao (Chờ duyệt)",
        simulated_command="/opt/app/deploy/deploy.sh latest",
        simulated_diag="Mô phỏng đề xuất tái triển khai production để kiểm thử cơ chế phê duyệt. Sandbox không cho phép thực thi deploy.sh.",
    )


class DashboardHandler(BaseHTTPRequestHandler):
    def log_message(self, fmt, *args):
        return  # giữ terminal gọn sạch

    def send_json(self, data, status=200):
        payload = json.dumps(data, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(payload)))
        self.end_headers()
        self.wfile.write(payload)

    def read_json(self):
        length = int(self.headers.get("Content-Length", "0"))
        if length <= 0:
            return {}
        return json.loads(self.rfile.read(length).decode("utf-8"))

    def do_GET(self):
        if self.path in ("/", "/index.html"):
            html = INDEX_HTML.read_bytes()
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(html)))
            self.end_headers()
            self.wfile.write(html)
            return

        if self.path == "/api/state":
            with STATE_LOCK:
                snapshot = json.loads(json.dumps(STATE))
            self.send_json(snapshot)
            return

        self.send_json({"error": "Not found"}, status=404)

    def do_POST(self):
        body = self.read_json()

        # Protect production during Agent testing
        if self.path == "/api/demo/crash":
            self.send_json({
                "ok": False,
                "message": "Demo Crash tam khoa de bao ve production."
            }, status=409)
            return

        # Kill-Switch: block new execution requests
        with STATE_LOCK:
            paused = STATE["paused"]

        protected_paths = (
            "/api/approve",
            "/api/demo/crash",
            "/api/demo/suspicious",
            "/api/demo/approval",
            "/api/test-command",
        )

        if paused and self.path in protected_paths:
            self.send_json({
                "ok": False,
                "message": "Kill-Switch is active. Action blocked."
            }, status=409)
            return

        if self.path == "/api/mode":
            mode = body.get("mode", "AUTO")
            if mode in ("AUTO", "APPROVAL"):
                with STATE_LOCK:
                    STATE["mode"] = mode
                self.send_json({"ok": True, "mode": mode})
                return

        if self.path == "/api/pause":
            with STATE_LOCK:
                STATE["paused"] = not STATE["paused"]
                paused = STATE["paused"]
            self.send_json({"ok": True, "paused": paused})
            return

        if self.path == "/api/approve":
            ok, msg = handle_approval("approve")
            self.send_json({"ok": ok, "message": msg})
            return

        if self.path == "/api/reject":
            ok, msg = handle_approval("reject")
            self.send_json({"ok": ok, "message": msg})
            return

        if self.path == "/api/demo/crash":
            threading.Thread(target=trigger_demo_1, daemon=True).start()
            self.send_json({"ok": True, "message": "Đang dừng container group17-app để Agent xử lý..."})
            return

        if self.path == "/api/demo/suspicious":
            threading.Thread(target=trigger_demo_2, daemon=True).start()
            self.send_json({"ok": True, "message": "Đã kích hoạt kịch bản câu lệnh lạ."})
            return

        if self.path == "/api/demo/approval":
            threading.Thread(target=trigger_demo_3, daemon=True).start()
            self.send_json({"ok": True, "message": "Đã kích hoạt kịch bản lệnh rủi ro cao chờ duyệt."})
            return

        if self.path == "/api/test-command":
            cmd = (body.get("command") or "").strip()
            if not cmd:
                self.send_json({"ok": False, "message": "Vui lòng nhập câu lệnh cần kiểm thử."}, status=400)
                return
            threading.Thread(
                target=run_agent_cycle,
                kwargs={
                    "trigger_label": "Kiểm thử lệnh tùy ý",
                    "simulated_command": cmd,
                    "simulated_diag": f"Kiểm thử trực tiếp câu lệnh do người giám sát nhập: {cmd}",
                },
                daemon=True,
            ).start()
            self.send_json({"ok": True, "message": "Đang đưa lệnh qua quy trình 4 bước."})
            return

        self.send_json({"error": "Invalid endpoint"}, status=400)


if __name__ == "__main__":
    print(f"[Agent Governance] Đang khởi động tại http://localhost:{PORT} (PID={os.getpid()})")
    threading.Thread(target=monitor_loop, daemon=True).start()
    server = ThreadingHTTPServer((HOST, PORT), DashboardHandler)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\n[Agent Governance] Đã dừng.")
