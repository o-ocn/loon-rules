#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
scripts/notify_telegram.py
轻量 Telegram 异常通知与去重调度脚本。
特性：
1. 仅依赖 Python 标准库（urllib, json, os, sys, time, re）。
2. 输入脱敏与安全：
   - 剥离不可信输入的不可见控制字符、清除常见凭据模式与 URL userinfo/query；
   - 发送前对本次使用的 bot_token 与 chat_id 进行精确掩码处理；
   - 纯文本发送，不开启 parse_mode，防止 Markdown/HTML 注入与解析崩溃；
   - decision 事件描述为空时必须严格拒绝并退出。
3. 凭据与安全：使用 TELEGRAM_BOT_TOKEN 与 TELEGRAM_CHAT_ID。
   严格禁止输出 Token、Chat ID、完整请求 URL、响应正文或异常堆栈原文；
   仅返回固定的错误类别枚举与状态码。
4. 容错与重试：
   - sendMessage 采用 HTTPS POST，设置 15 秒超时；
   - 支持 HTTP 200/429 的 retry_after 响应解析（上限等待 10s，负值/非法值防护，超过上限立即失败）；
   - 最多 3 次有界重试，总等待时间受限；
   - 严格校验 HTTP 200 与响应 json["ok"] == True。
5. 智能去重与生命周期管理：
   - 24 小时内同类故障仅发送一次（基于按 scope 隔离的状态 JSON 文件）；
    - 正常成功只上报状态；前一可信执行失败时静默发送恢复并解除抑制；
   - 主动取消/跳过（cancelled, skipped, neutral）保持静默不发告警；
   - 针对真正异常（failure, timed_out, action_required 等）告警；
   - 发送失败不记录为已送达；
   - 人工触发（test/decision）旁路去重，立即发送。
6. 事件安全过滤契约：
   - 提供 validate_event_source 纯函数供外部调用与测试，严格核验 repository, head_repo, branch, event 等白名单。
"""

import os
import sys
import json
import time
import re
import urllib.request
import urllib.error
from datetime import datetime, timezone

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
if hasattr(sys.stderr, "reconfigure"):
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")

MAX_RETRY_ATTEMPTS = 3
REQUEST_TIMEOUT_SECONDS = 15
DEFAULT_SUPPRESSION_HOURS = 24
MAX_WAIT_SECONDS_LIMIT = 10

ALERT_WORTHY_CONCLUSIONS = {"failure", "timed_out", "action_required"}
RECOVERY_CONCLUSIONS = {"success"}
IGNORE_CONCLUSIONS = {"cancelled", "skipped", "neutral"}

WATCHED_WORKFLOWS = {"Sync Upstream and Build Loon Rules", "Shadow Audit Scheduled Run"}

WORKFLOW_FILES = {
    "Sync Upstream and Build Loon Rules": ("sync-and-build.yml", "rules"),
    "Shadow Audit Scheduled Run": ("shadow-audit.yml", "shadow"),
}
STEP_REASONS = {
    "Install Dependencies": "更新所需组件准备失败",
    "Build Rulesets and Diagnostics": "规则构建未通过",
    "Run Integrity and Anti-Collision Tests": "规则完整性检查未通过",
    "Run Cross-Border Shared Infrastructure and Collision Check": "分流规则冲突检查未通过",
    "Run Diagnostic Plugin Fixture Tests": "诊断插件检查未通过",
    "Run Telegram Alert Suite and Health Contract Tests": "通知与健康检查未通过",
    "Compile tested Pages Functions": "网站接口编译未通过",
    "Pre-Release Local Integrity Gate (Fail-Stop Release Barrier)": "发布前完整性检查未通过",
    "Commit and Push if Changed": "更新结果未能保存到仓库",
    "Post-Release Mirrors and CDN Health Alert Gate": "发布后的规则镜像检查未通过",
    "Check deployment credentials": "网站发布凭据检查未通过",
    "Verify downloaded release integrity": "网站发布包校验未通过",
    "Check release is current before deployment": "网站发布版本检查未通过",
    "Deploy verified release to Cloudflare Pages": "网站发布未完成",
    "Verify public Cloudflare Pages release": "网站发布后检查未通过",
    "Execute Shadow Audit Pipeline": "上游影子审计未通过",
    "Verify Audit Reports and State Generated": "影子审计报告校验未通过",
    "Run Score Engine Regression Tests": "影子审计评分检查未通过",
    "Commit and Push Verified Shadow Audit and Health State": "影子审计结果未能保存到仓库",
    "Shadow Audit Final Quality Gate": "影子审计健康检查未通过",
}


def failure_reason(step):
    """只解释已知步骤，不从步骤名猜测网络或凭据的具体错误。"""
    step = step.removeprefix("Cloudflare Pages - ")
    return STEP_REASONS.get(step, "更新检查未通过，具体原因待核实")


def github_json(path, token):
    """仅访问本仓库元数据；禁止调用日志端点或外部提供的 URL。"""
    request = urllib.request.Request(
        "https://api.github.com/repos/o-ocn/loon-rules/actions/" + path,
        headers={"Authorization": "Bearer " + token, "User-Agent": "Loon-Rules-State/1.0"},
    )
    with urllib.request.urlopen(request, timeout=10) as response:
        data = json.loads(response.read(2_000_000).decode("utf-8"))
    if not isinstance(data, dict):
        raise ValueError("INVALID_METADATA")
    return data


def trusted_run(run, name):
    return (isinstance(run, dict) and run.get("name") == name
            and type(run.get("id")) is int and run["id"] > 0
            and type(run.get("run_number")) is int
            and type(run.get("run_attempt")) is int
            and run.get("status") == "completed"
            and validate_event_source({"repository": "o-ocn/loon-rules", "event_name": "workflow_run",
                "head_repo": (run.get("head_repository") or {}).get("full_name"),
                "head_branch": run.get("head_branch"), "trigger_event": run.get("event")})[0])


def run_order(run):
    return run["run_number"], run["run_attempt"]


def completed_millis(value):
    if not isinstance(value, str):
        raise ValueError("MISSING_COMPLETION")
    parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if parsed.tzinfo is None:
        raise ValueError("MISSING_TIMEZONE")
    result = int(parsed.timestamp() * 1000)
    if result <= 0 or result > int(time.time() * 1000):
        raise ValueError("INVALID_COMPLETION")
    return result


def run_report(run, token):
    # attempt 固定：重跑不会把旧回调绑定到另一次执行的 jobs。
    data = github_json(f"runs/{run['id']}/attempts/{run['run_attempt']}/jobs?per_page=100", token)
    jobs = data.get("jobs")
    if not isinstance(jobs, list) or not jobs or data.get("total_count") != len(jobs):
        raise ValueError("INCOMPLETE_JOBS")
    completed = max(completed_millis(job.get("completed_at")) for job in jobs)
    conclusion = run.get("conclusion")
    allowed = ALERT_WORTHY_CONCLUSIONS | RECOVERY_CONCLUSIONS | IGNORE_CONCLUSIONS
    status = conclusion if conclusion in allowed else "unknown"
    if status == "success" and any(job.get("conclusion") != "success" for job in jobs):
        raise ValueError("INCOMPLETE_SUCCESS")
    if status == "success" and run["name"] == "Sync Upstream and Build Loon Rules":
        if {job.get("name") for job in jobs} != {"build-and-validate", "Cloudflare Pages deployment"}:
            raise ValueError("INCOMPLETE_RELEASE")
        pages = next(job for job in jobs if job["name"] == "Cloudflare Pages deployment")
        outcomes = {step.get("name"): step.get("conclusion") for step in pages.get("steps", [])}
        if any(outcomes.get(step) != "success" for step in (
                "Deploy verified release to Cloudflare Pages", "Verify public Cloudflare Pages release")):
            status = "unknown"  # 过期包被安全跳过，不等于本次网站成功发布。
    failed_step = "generic"
    for job in jobs:
        if job.get("conclusion") in ALERT_WORTHY_CONCLUSIONS:
            for step in job.get("steps", []):
                if step.get("conclusion") in ALERT_WORTHY_CONCLUSIONS:
                    candidate = step.get("name", "")
                    # 未知名称绝不进入摘要；旧通知仍可保留安全步骤签名。
                    failed_step = sanitize_text(candidate, 80) or "generic"
                    break
            if job.get("name") == "Cloudflare Pages deployment":
                failed_step = "Cloudflare Pages - " + failed_step
            break
    reason = ("规则与网站更新检查通过" if run["name"] == "Sync Upstream and Build Loon Rules"
              else "影子审计检查通过") if status == "success" else (
              failure_reason(failed_step) if status in ALERT_WORTHY_CONCLUSIONS
              else "本次执行未完成更新，状态待核实")
    return {"status": status, "completedAt": completed, "reason": reason}, failed_step


def workflow_runs(name, token, status="completed"):
    filename = WORKFLOW_FILES[name][0]
    data = github_json(f"workflows/{filename}/runs?branch=main&status={status}&per_page=100", token)
    rows = data.get("workflow_runs")
    if not isinstance(rows, list):
        raise ValueError("INVALID_RUN_LIST")
    return sorted((row for row in rows if trusted_run(row, name)), key=run_order, reverse=True)


def collect_workflow_state(token, event_run):
    """聚合当前历史，而非回调时间；查不到可信最新就不写任何状态。"""
    snapshot = {}
    recovery = False
    current_step = None
    stale = False
    for name, (_, field) in WORKFLOW_FILES.items():
        rows = workflow_runs(name, token)
        if not rows:
            raise ValueError("LATEST_UNAVAILABLE")
        latest = rows[0]
        report, step = run_report(latest, token)
        successes = [row for row in rows if row.get("conclusion") == "success"]
        if not successes:
            successes = workflow_runs(name, token, "success")
        last_success = None
        for candidate in successes:
            success_report = report if candidate["id"] == latest["id"] else run_report(candidate, token)[0]
            if success_report["status"] == "success":
                last_success = success_report["completedAt"]
                break
        report["lastSuccessAt"] = last_success
        snapshot[field] = report
        if event_run.get("name") == name:
            if not trusted_run(event_run, name):
                raise ValueError("UNTRUSTED_CALLBACK")
            stale = (event_run["id"], event_run["run_attempt"]) != (latest["id"], latest["run_attempt"])
            if not stale:
                current_step = step
                previous = next((row for row in rows[1:] if row.get("conclusion") not in IGNORE_CONCLUSIONS), None)
                # runs 列表只留最新 attempt；跳过取消尝试，寻找前一个真实状态。
                for attempt in range(latest["run_attempt"] - 1, 0, -1):
                    candidate = github_json(f"runs/{latest['id']}/attempts/{attempt}", token)
                    if not trusted_run(candidate, name) or candidate["id"] != latest["id"] or candidate["run_attempt"] != attempt:
                        raise ValueError("INVALID_PREVIOUS_ATTEMPT")
                    if candidate.get("conclusion") not in IGNORE_CONCLUSIONS:
                        previous = candidate
                        break
                recovery = (report["status"] == "success" and previous is not None
                            and trusted_run(previous, name) and run_order(previous) < run_order(latest)
                            and previous.get("conclusion") in ALERT_WORTHY_CONCLUSIONS)
    snapshot["observedAt"] = max(snapshot["rules"]["completedAt"], snapshot["shadow"]["completedAt"])
    snapshot["lastRulesWebsiteSuccessAt"] = snapshot["rules"]["lastSuccessAt"]
    snapshot["summary"] = "规则与网站：" + snapshot["rules"]["reason"] + "；影子审计：" + snapshot["shadow"]["reason"]
    return snapshot, recovery, current_step, stale


def send_notifyhub_state(url, key, snapshot):
    if not url or not key:
        print("[!] STATE_CREDENTIALS_MISSING")
        return False
    try:
        endpoint = "MATCHED" if url.rstrip("/") == "https://notify-hub.o-ous.workers.dev" else "OTHER"
        print(f"[*] STATE_ENDPOINT {endpoint}")
        request = urllib.request.Request(url.rstrip("/") + "/api/v1/state",
            data=json.dumps({"project": "loon-rules", "snapshot": snapshot}, ensure_ascii=False, allow_nan=False).encode("utf-8"),
            headers={"Authorization": "Bearer " + key, "Content-Type": "application/json",
                     "User-Agent": "Loon-Rules-Alerter/2.0"}, method="POST")
        with urllib.request.urlopen(request, timeout=REQUEST_TIMEOUT_SECONDS) as response:
            data = json.loads(response.read(8192).decode("utf-8"))
            if response.status == 200 and isinstance(data, dict) and data.get("ok") is True:
                return True
            status = response.status if type(response.status) is int else 0
            print(f"[!] STATE_RESPONSE_NOT_OK status={status}")
    except urllib.error.HTTPError as error:
        status = error.code if type(error.code) is int else 0
        code = "UNCLASSIFIED"
        headers = error.headers or {}
        edge = any(str(name).lower() == "cf-ray" or "cloudflare" in (str(name) + str(value)).lower()
                   for name, value in headers.items())
        try:
            raw = error.read(8192).decode("utf-8", errors="replace")
            edge = edge or any(marker in raw.lower() for marker in (
                "error code: 1020", "error code: 1010", "error code: 1006", "error code: 1015"))
            body = json.loads(raw)
            candidate = body.get("code") if isinstance(body, dict) else None
            if isinstance(candidate, str) and candidate in {
                    "INVALID_API_KEY", "PROJECT_DISABLED", "PROJECT_NOT_FOUND",
                    "FORBIDDEN", "UNAUTHORIZED", "INVALID_OBSERVATION"}:
                code = candidate
        except Exception:
            pass  # 只允许固定错误码，不回显正文、解析异常或动态 code。
        print(f"[!] STATE_HTTP_ERROR status={status} code={code} EDGE_RESPONSE={'true' if edge else 'false'}")
    except Exception as error:
        kind = type(error).__name__
        safe_kind = kind if kind in {"URLError", "TimeoutError", "JSONDecodeError", "UnicodeDecodeError", "ValueError", "TypeError", "OSError"} else "OTHER"
        print(f"[!] STATE_EXCEPTION type={safe_kind}")
    return False

def trusted_runtime_event():
    """Validate the actual Actions event before reading notification input."""
    if os.environ.get("GITHUB_ACTIONS") != "true":
        return True
    try:
        with open(os.environ["GITHUB_EVENT_PATH"], encoding="utf-8") as f:
            event = json.load(f)
        run = event.get("workflow_run", {})
        event_name = os.environ.get("GITHUB_EVENT_NAME", "")
        if event_name == "workflow_run" and run.get("name") not in WATCHED_WORKFLOWS:
            return False
        return validate_event_source({
            "repository": os.environ.get("GITHUB_REPOSITORY", ""),
            "event_name": event_name,
            "head_repo": run.get("head_repository", {}).get("full_name", ""),
            "head_branch": run.get("head_branch", ""),
            "trigger_event": run.get("event", ""),
            "ref_name": os.environ.get("GITHUB_REF_NAME", ""),
        })[0]
    except Exception:
        return False

def validate_event_source(event_payload):
    """
    数据驱动核验事件来源是否受信：
    event_payload 包含:
      - repository: 仓库全名
      - event_name: workflow_run 或 workflow_dispatch
      - head_repo: 运行源仓库全名
      - head_branch: 分支
      - trigger_event: push, schedule, workflow_dispatch, pull_request 等
    返回 (is_valid, reason)
    """
    repo = event_payload.get("repository", "")
    if repo != "o-ocn/loon-rules":
        return False, f"Untrusted repository: {repo}"

    event_name = event_payload.get("event_name", "")
    if event_name not in ("workflow_run", "workflow_dispatch"):
        return False, f"Unsupported event name: {event_name}"

    if event_name == "workflow_run":
        head_repo = event_payload.get("head_repo", "")
        if head_repo != "o-ocn/loon-rules":
            return False, f"Untrusted head repository: {head_repo}"

        head_branch = event_payload.get("head_branch", "")
        if head_branch != "main":
            return False, f"Non-main branch: {head_branch}"

        trigger_event = event_payload.get("trigger_event", "")
        if trigger_event not in ("push", "schedule", "workflow_dispatch"):
            return False, f"Untrusted trigger event: {trigger_event}"

    elif event_name == "workflow_dispatch":
        ref_name = event_payload.get("ref_name", "")
        if ref_name != "main":
            return False, f"Non-main dispatch ref: {ref_name}"

    return True, "VALID_TRUSTED_EVENT"

def sanitize_text(text, max_length=1000):
    """
    清洗不可信输入：
    1. 剥离不可打印控制字符（保留换行 \n 与常规空格）。
    2. 清理常见凭据模式 (Token, Key, Bearer, Passwd) 与 URL userinfo/query 参数。
    3. 限制最大长度。
    """
    if text is None:
        return ""
    if not isinstance(text, str):
        text = str(text)
    
    # 移除非打印字符（保留 \n, \r, \t 及可打印字符）
    cleaned = re.sub(r"[^\x20-\x7E\r\n\t\u4e00-\u9fa5\u3000-\u303f\uff00-\uffef]", "", text)
    # 脱敏 URL 中的 query 参数与 userinfo (例如 https://user:pass@host/path?token=xxx)
    cleaned = re.sub(r"https?://([^/@:]+):([^/@:]+)@", "https://***:***@", cleaned)
    cleaned = re.sub(r"([?&](?:token|key|secret|password|chat_id)=)[^&\s]+", r"\1***", cleaned, flags=re.IGNORECASE)
    # 脱敏明显的常见 token/secret 模式 (例如 bot123456:ABC-DEF...)
    cleaned = re.sub(r"(bot[0-9]{8,12}:[a-zA-Z0-9_-]{20,50})", "bot***:***", cleaned)
    cleaned = re.sub(r"(?<![A-Za-z0-9_])(?:bot)?\d{6,16}:[A-Za-z0-9_-]{20,70}", "***", cleaned)
    cleaned = re.sub(r"(?i)\b(?:token|api[_-]?key|secret|password|passwd)\s*[:=]\s*[^\s,;]+", "credential=***", cleaned)
    cleaned = re.sub(r"(?i)\bBearer\s+\S+", "Bearer ***", cleaned)
    
    cleaned = cleaned.strip()
    if len(cleaned) > max_length:
        cleaned = cleaned[:max_length] + " [TRUNCATED]"
    return cleaned

def mask_sensitive_tokens(message, tokens_to_mask):
    """在发送前将已知 Token 和 ChatID 进行精确掩码"""
    res = message
    for tok in tokens_to_mask:
        if tok and len(tok) >= 4:
            res = res.replace(tok, "***")
    return res

def parse_retry_after(raw_val):
    """安全解析 retry_after 参数，处理负值、非数字与超界值"""
    try:
        val = int(raw_val)
        if val <= 0:
            return 1
        if val > MAX_WAIT_SECONDS_LIMIT:
            return -1  # 超过允许上限，标记拒绝继续重试
        return val
    except Exception:
        return 2

def send_telegram_message(bot_token, chat_id, message_text):
    """
    调用 Telegram Bot API 发送消息。
    严格防泄漏红线：
    1. 绝对不打印 bot_token、chat_id 或请求完整 URL；
    2. 绝对不打印 API 响应正文、响应 description 或异常文本原文；
    3. 仅返回固定的错误类别枚举与数值码。
    """
    if not bot_token or not chat_id:
        print("[!] 错误: 未配置 TELEGRAM_BOT_TOKEN 或 TELEGRAM_CHAT_ID (未接入/未发送)")
        return False, "CREDENTIALS_MISSING"

    # 发送前对文本进行已知凭据精确掩码
    safe_message = mask_sensitive_tokens(message_text, [bot_token, chat_id])

    api_url = f"https://api.telegram.org/bot{bot_token}/sendMessage"
    payload = {
        "chat_id": chat_id,
        "text": safe_message,
        "disable_web_page_preview": True
    }
    encoded_data = json.dumps(payload).encode("utf-8")

    last_error_code = "UNKNOWN"
    for attempt in range(1, MAX_RETRY_ATTEMPTS + 1):
        req = urllib.request.Request(
            api_url,
            data=encoded_data,
            headers={
                "Content-Type": "application/json",
                "User-Agent": "Loon-Rules-Alerter/1.0"
            },
            method="POST"
        )
        try:
            with urllib.request.urlopen(req, timeout=REQUEST_TIMEOUT_SECONDS) as resp:
                status_code = resp.status
                resp_body = resp.read().decode("utf-8", errors="replace")
                try:
                    resp_json = json.loads(resp_body)
                except Exception:
                    resp_json = {}
                
                if status_code == 200 and resp_json.get("ok") is True:
                    print("[✓] Telegram 消息发送成功 (ok=true)")
                    return True, "SUCCESS"
                else:
                    raw_code = resp_json.get("error_code", status_code)
                    err_code = raw_code if type(raw_code) is int and 100 <= raw_code <= 599 else "UNKNOWN"
                    last_error_code = f"API_ERROR_{err_code}"
                    print(f"[!] 尝试 {attempt}/{MAX_RETRY_ATTEMPTS} 响应异常 (错误码: {err_code})")
                    
                    # 检查 HTTP 200 下的 retry_after
                    retry_after_param = resp_json.get("parameters", {}).get("retry_after")
                    if retry_after_param is not None:
                        wait_sec = parse_retry_after(retry_after_param)
                        if wait_sec < 0:
                            print(f"[!] 速率限制等待时间超上限，终止重试。")
                            return False, "RATE_LIMIT_EXCEEDED_MAX_WAIT"
                        time.sleep(wait_sec)
                    else:
                        time.sleep(attempt * 1.0)
        except urllib.error.HTTPError as e:
            last_error_code = f"HTTP_{e.code}"
            print(f"[!] 尝试 {attempt}/{MAX_RETRY_ATTEMPTS} HTTP 状态码: {e.code}")
            if e.code == 429:
                wait_sec = 2
                try:
                    # 读取 e.fp 或 e.read() 获取参数
                    err_body = e.read()
                    if isinstance(err_body, bytes):
                        err_body = err_body.decode("utf-8", errors="replace")
                    err_json = json.loads(err_body)
                    retry_after_param = err_json.get("parameters", {}).get("retry_after")
                    if retry_after_param is not None:
                        wait_sec = parse_retry_after(retry_after_param)
                except Exception:
                    pass
                if wait_sec < 0:
                    print(f"[!] 429 速率限制等待时间超上限，终止重试。")
                    return False, "RATE_LIMIT_EXCEEDED_MAX_WAIT"
                time.sleep(wait_sec)
            else:
                time.sleep(attempt * 1.0)
        except Exception:
            last_error_code = "NETWORK_TRANSPORT_ERROR"
            print(f"[!] 尝试 {attempt}/{MAX_RETRY_ATTEMPTS} 网络传输异常")
            time.sleep(attempt * 1.0)

    return False, f"FAILED_AFTER_RETRIES_{last_error_code}"


def send_notifyhub_message(
    notify_hub_url,
    notify_hub_key,
    title,
    message_text,
    level="error",
    run_url="",
    project="loon-rules",
    incident_key=None,
    resolved=False,
    delivery_key=None,
):
    """
    通过个人统一通知中心 NotifyHub (POST /api/v1/notify) 发送通知。
    严格防泄漏红线：
    1. 绝对不打印 notify_hub_key、完整 URL、API 响应正文或异常堆栈原文；
    2. 发送前对文本进行已知密钥精确掩码；
    3. 仅返回固定的错误类别枚举与状态码，严格校验 HTTP 200 与 json["ok"] == True。
    """
    if not notify_hub_url or not notify_hub_key:
        print("[!] 错误: 未配置 NOTIFY_HUB_URL 或 NOTIFY_HUB_KEY (未接入/未发送)")
        return False, "NOTIFYHUB_CREDENTIALS_MISSING"

    safe_title = mask_sensitive_tokens(sanitize_text(title, 180), [notify_hub_key])
    safe_message = mask_sensitive_tokens(message_text, [notify_hub_key])
    endpoint = notify_hub_url.rstrip("/") + "/api/v1/notify"

    payload = {
        "project": project,
        "level": level,
        "title": safe_title or "Loon Rules 通知",
        "message": safe_message,
    }
    if incident_key:
        payload["incidentKey"] = incident_key
    if delivery_key:
        payload["deliveryKey"] = delivery_key
    if resolved:
        payload["resolved"] = True
        payload["silent"] = True
    clean_url = sanitize_text(run_url, 500)
    if clean_url.startswith("http://") or clean_url.startswith("https://"):
        payload["url"] = clean_url

    encoded_data = json.dumps(payload).encode("utf-8")

    last_error_code = "UNKNOWN"
    for attempt in range(1, MAX_RETRY_ATTEMPTS + 1):
        req = urllib.request.Request(
            endpoint,
            data=encoded_data,
            headers={
                "Authorization": f"Bearer {notify_hub_key}",
                "Content-Type": "application/json",
                "User-Agent": "Loon-Rules-Alerter/2.0",
            },
            method="POST",
        )
        try:
            with urllib.request.urlopen(req, timeout=REQUEST_TIMEOUT_SECONDS) as resp:
                status_code = resp.status
                resp_body = resp.read().decode("utf-8", errors="replace")
                try:
                    resp_json = json.loads(resp_body)
                except Exception:
                    return False, "DELIVERY_UNCERTAIN"

                if (not isinstance(resp_json, dict) or type(resp_json.get("ok")) is not bool
                        or resp_json.get("deliveryUncertain") is True):
                    return False, "DELIVERY_UNCERTAIN"

                if status_code == 200 and resp_json.get("ok") is True:
                    print("[✓] NotifyHub 通知发送成功 (ok=true)")
                    return True, "SUCCESS"
                else:
                    raw_code = resp_json.get("statusCode", status_code)
                    err_code = raw_code if type(raw_code) is int and 100 <= raw_code <= 599 else "UNKNOWN"
                    last_error_code = f"API_ERROR_{err_code}"
                    print(f"[!] 尝试 {attempt}/{MAX_RETRY_ATTEMPTS} NotifyHub 响应异常 (状态码: {err_code})")
                    return False, "DELIVERY_UNCERTAIN"
        except urllib.error.HTTPError as e:
            last_error_code = f"HTTP_{e.code}"
            print(f"[!] 尝试 {attempt}/{MAX_RETRY_ATTEMPTS} NotifyHub HTTP 状态码: {e.code}")
            if e.code == 504:
                return False, "DELIVERY_UNCERTAIN"
            if e.code == 429:
                wait_sec = 2
                try:
                    err_body = e.read()
                    if isinstance(err_body, bytes):
                        err_body = err_body.decode("utf-8", errors="replace")
                    err_json = json.loads(err_body)
                    if isinstance(err_json, dict) and err_json.get("deliveryUncertain") is True:
                        return False, "DELIVERY_UNCERTAIN"
                    retry_after_param = err_json.get("retryAfter")
                    if retry_after_param is not None:
                        wait_sec = parse_retry_after(retry_after_param)
                except Exception:
                    pass
                if wait_sec < 0:
                    print("[!] 429 速率限制等待时间超上限，终止重试。")
                    return False, "RATE_LIMIT_EXCEEDED_MAX_WAIT"
                time.sleep(wait_sec)
            elif e.code in (400, 401, 403, 404):
                # 客户端参数或鉴权明确失败，不盲目重试
                return False, f"CLIENT_ERROR_HTTP_{e.code}"
            else:
                return False, "DELIVERY_UNCERTAIN"
        except Exception:
            # 请求可能已送达；不能通过重试制造重复通知。
            return False, "DELIVERY_UNCERTAIN"

    return False, f"FAILED_AFTER_RETRIES_{last_error_code}"

class AlertDeduplicator:
    """基于本地状态 JSON 文件的故障去重器"""
    def __init__(self, state_file_path):
        self.state_file_path = state_file_path
        self.state = self._load()

    def _load(self):
        if self.state_file_path and os.path.isfile(self.state_file_path):
            try:
                with open(self.state_file_path, "r", encoding="utf-8") as f:
                    value = json.load(f)
                    return value if isinstance(value, dict) else {}
            except Exception:
                return {}
        return {}

    def save(self):
        if not self.state_file_path:
            return False
        try:
            os.makedirs(os.path.dirname(os.path.abspath(self.state_file_path)), exist_ok=True)
            with open(self.state_file_path, "w", encoding="utf-8") as f:
                json.dump(self.state, f, indent=2, ensure_ascii=False)
                f.write("\n")
            return True
        except Exception:
            return False

    def should_suppress(self, alert_key, suppression_hours=DEFAULT_SUPPRESSION_HOURS):
        """检查是否在抑制期内"""
        entry = self.state.get(alert_key)
        if not isinstance(entry, dict):
            return False
        last_sent_ts = entry.get("last_sent_epoch", 0)
        if type(last_sent_ts) not in (int, float):
            return False
        current_ts = int(time.time())
        hours_elapsed = (current_ts - last_sent_ts) / 3600.0
        if 0 <= hours_elapsed < suppression_hours:
            return True
        return False

    def mark_sent(self, alert_key):
        """记录成功送达时刻"""
        self.state[alert_key] = {
            "last_sent_epoch": int(time.time()),
            "last_sent_iso": datetime.now(timezone.utc).isoformat()
        }

    def delivery_status(self, key):
        entry = self.state.get(key)
        return entry.get("delivery") if isinstance(entry, dict) else None

    def mark_delivery(self, key, status):
        # unknown 不是已送达，不写 last_sent_*；同一源执行不自动重发。
        self.state[key] = {"delivery": status}

    def clear(self, alert_key):
        """解除故障抑制（恢复正常）"""
        if alert_key in self.state:
            del self.state[alert_key]

    def clear_workflow(self, workflow_name):
        for key in list(self.state):
            if key.startswith(workflow_name + "::"):
                self.clear(key)

def build_alert_message(event_type, context):
    """
    格式化通知纯文本消息。
    不包含日志原文、上游返回正文或敏感凭据。
    """
    workflow_name = sanitize_text(context.get("workflow_name", "Unknown Workflow"), 100)
    failed_step = sanitize_text(context.get("failed_step", ""), 80)
    run_url = sanitize_text(context.get("run_url", ""), 200)
    conclusion = sanitize_text(context.get("conclusion", "failure"), 50)
    custom_desc = sanitize_text(context.get("description", ""), 300)
    if event_type in ("test", "decision"):
        now_str = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")
    else:
        completed_at = context.get("completed_at_ms")
        now_str = (datetime.fromtimestamp(completed_at / 1000, timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")
                   if type(completed_at) in (int, float) and completed_at > 0 else "执行完成时间待核实")

    if event_type == "test":
        return (
            f"🔔 [Loon Rules 通知测试通道]\n"
            f"• 状态: 连通性测试 (通道验证)\n"
            f"• 说明: {custom_desc or 'Telegram 通道工作正常'}\n"
            f"• 时间: {now_str}\n"
            f"• 来源: {run_url or 'Manual Dispatch'}"
        )
    elif event_type == "decision":
        return (
            f"⚠️ [Loon Rules 待办决策提醒]\n"
            f"• 状态: AI 预审完毕，确需所有者关注或决策\n"
            f"• 事项: {custom_desc}\n"
            f"• 时间: {now_str}\n"
            f"• 来源: {run_url or 'Manual Dispatch'}"
        )
    else:  # workflow_failure
        if failed_step.startswith("Cloudflare Pages - "):
            title = "网站部署异常"
        elif workflow_name == "Sync Upstream and Build Loon Rules":
            title = "规则更新异常"
        else:
            title = "工作流异常告警"
        step_line = f"\n• 失败步骤: {failed_step}" if failed_step else ""
        result_label = {"failure": "失败", "timed_out": "执行超时", "action_required": "需要处理"}.get(conclusion, "状态待核实")
        return (
            f"🚨 [Loon Rules {title}]\n"
            f"• 流水线: {workflow_name}\n"
            f"• 结果: {result_label}{step_line}\n"
            f"• 详情: {custom_desc or failure_reason(failed_step)}\n"
            f"• 时间: {now_str}\n"
            f"• 链接: {run_url}"
        )

def build_notifyhub_meta(event_type, context):
    """根据事件类型确定 NotifyHub 的通知级别与简洁标题。"""
    workflow_name = sanitize_text(context.get("workflow_name", "Unknown Workflow"), 100)
    failed_step = sanitize_text(context.get("failed_step", ""), 80)
    if event_type == "test":
        return "info", "通知测试通道"
    if event_type == "decision":
        return "warning", "待办决策提醒"
    if failed_step.startswith("Cloudflare Pages - "):
        return "error", "网站部署异常"
    if workflow_name == "Sync Upstream and Build Loon Rules":
        return "error", "规则更新异常"
    return "error", "工作流异常告警"


def main():
    if not trusted_runtime_event():
        print("[*] Untrusted event ignored; no notification sent.")
        sys.exit(0)
    import argparse
    parser = argparse.ArgumentParser(description="Loon Telegram Alert CLI")
    parser.add_argument("--event-type", required=True, choices=["workflow_run", "test", "decision"],
                        help="事件类型")
    parser.add_argument("--workflow-name", default="")
    parser.add_argument("--failed-step", default="")
    parser.add_argument("--conclusion", default="failure")
    parser.add_argument("--run-url", default="")
    parser.add_argument("--description", default="")
    parser.add_argument("--dedup-state-file", default="")
    parser.add_argument("--suppression-hours", type=float, default=24.0)
    args = parser.parse_args()

    notify_hub_url = os.environ.get("NOTIFY_HUB_URL", "").strip()
    notify_hub_key = os.environ.get("NOTIFY_HUB_KEY", "").strip()
    bot_token = os.environ.get("TELEGRAM_BOT_TOKEN", "").strip()
    chat_id = os.environ.get("TELEGRAM_CHAT_ID", "").strip()

    # 1. 严格参数校验：decision 事件说明不能为空
    cleaned_desc = sanitize_text(args.description, 300)
    if args.event_type == "decision" and not cleaned_desc:
        print("❌ 错误: decision 待办决策提醒必须提供明确的简短说明，不可为空。")
        sys.exit(1)

    context = {
        "workflow_name": args.workflow_name,
        "failed_step": sanitize_text(args.failed_step, 80),
        "run_url": args.run_url,
        "conclusion": args.conclusion,
        "description": cleaned_desc
    }

    dedup = AlertDeduplicator(args.dedup_state_file)
    # 按工作流名称 + 失败步骤签名组合生成细粒度 alert_key，防止不同步骤故障被简单整流吞掉
    base_wf = sanitize_text(args.workflow_name or "default_workflow", 60)
    step_tag = sanitize_text(args.failed_step or "generic", 40)
    alert_key = f"{base_wf}::{step_tag}"

    conclusion_lower = args.conclusion.lower().strip()
    state_ok = True
    recovery = False
    recovery_key = None
    delivery_key = None

    if args.event_type == "workflow_run":
        # 真实 Actions 回调必须取最新元数据，合成/旧兼容调用不访问网络。
        if os.environ.get("GITHUB_ACTIONS") == "true":
            state_ok = False
            try:
                with open(os.environ["GITHUB_EVENT_PATH"], encoding="utf-8") as source:
                    event_run = json.load(source)["workflow_run"]
                scope = WORKFLOW_FILES[event_run["name"]][1]
                kind = "recovery" if event_run.get("conclusion") == "success" else "failure"
                delivery_key = f"loon:{scope}:{event_run['id']}:{event_run['run_attempt']}:{kind}"
                snapshot, recovery, actual_step, stale = collect_workflow_state(os.environ["GH_TOKEN"], event_run)
                state_ok = send_notifyhub_state(notify_hub_url, notify_hub_key, snapshot)
                if stale:
                    print("[*] 旧回调仅同步最新状态，不发送过时通知。")
                    sys.exit(0 if state_ok else 1)
                # 不信任单独传入的 conclusion/step，使用受信回调与固定 jobs 元数据。
                conclusion_lower = event_run.get("conclusion", "").lower()
                args.failed_step = actual_step or "generic"
                context.update(failed_step=args.failed_step, conclusion=conclusion_lower,
                               completed_at_ms=snapshot[scope]["completedAt"])
                step_tag = sanitize_text(args.failed_step, 40)
                alert_key = f"{base_wf}::{step_tag}"
                recovery_key = f"recovery::{base_wf}::{event_run['id']}::{event_run['run_attempt']}"
            except Exception:
                print("[!] 最新执行报告暂无法核实，未上报状态或推测恢复。")
        incident_key = "loon-rules:" + WORKFLOW_FILES.get(args.workflow_name, ("", "unknown"))[1]
        # 恢复事件判断：若成功，解除该工作流下所有步骤去重抑制
        if conclusion_lower in RECOVERY_CONCLUSIONS:
            if not state_ok:
                print("[!] 执行状态未确认上报，保留故障账本。")
                sys.exit(1)
            if recovery and dedup.delivery_status(delivery_key) == "unknown":
                print("[!] 恢复通知投递未知，不自动重发；需核实实际收件。")
                sys.exit(1)
            if recovery and not dedup.should_suppress(recovery_key, suppression_hours=24 * 365):
                success, reason = send_notifyhub_message(notify_hub_url, notify_hub_key,
                    "更新已恢复", "规则与网站更新已恢复" if args.workflow_name == "Sync Upstream and Build Loon Rules"
                    else "影子审计已恢复", level="success", run_url=args.run_url,
                    incident_key=incident_key, resolved=True, delivery_key=delivery_key)
                if not success:
                    if reason == "DELIVERY_UNCERTAIN":
                        dedup.mark_delivery(delivery_key, "unknown")
                        if not dedup.save():
                            print("[!] 投递未知账本未能保存。")
                    print("[!] 恢复通知未确认送达，保留故障抑制。")
                    sys.exit(1)
                dedup.mark_sent(recovery_key)
                dedup.mark_delivery(delivery_key, "sent")
            print(f"[*] 工作流 {base_wf} 执行成功，静默并解除该工作流相关抑制。")
            dedup.clear_workflow(base_wf)
            saved = dedup.save()
            if not saved and args.dedup_state_file:
                print("[!] 警告: 去重账本状态保存失败")
                sys.exit(1)
            sys.exit(0 if state_ok else 1)

        # 忽略事件判断：主动取消或跳过不发告警
        if conclusion_lower in IGNORE_CONCLUSIONS:
            print(f"[*] 工作流状态为 {conclusion_lower}，跳过发送。")
            sys.exit(0 if state_ok else 1)

        # 仅对真正异常告警 (failure, timed_out, action_required 等)
        if conclusion_lower not in ALERT_WORTHY_CONCLUSIONS:
            print(f"[*] 状态 {conclusion_lower} 非关键告警类别，跳过发送。")
            sys.exit(0 if state_ok else 1)

        # 检查是否受 24h 去重抑制
        if delivery_key and dedup.delivery_status(delivery_key) == "unknown":
            print("[!] 本次故障通知投递未知，不自动重发；需核实实际收件。")
            sys.exit(1)
        if delivery_key and dedup.delivery_status(delivery_key) == "sent":
            print("[*] 同一执行故障通知已确认送达，不重复发送。")
            sys.exit(0 if state_ok else 1)
        if dedup.should_suppress(alert_key, suppression_hours=args.suppression_hours):
            print(f"[*] 故障 [{alert_key}] 处于 {args.suppression_hours}h 抑制期内，跳过重复通知。")
            sys.exit(0 if state_ok else 1)

    # 2. 构造安全纯文本消息
    message_text = build_alert_message(args.event_type, context)

    # 3. 发送消息：优先通过 NotifyHub 统一通知中心；仅在未配置 NotifyHub 且提供旧 Bot 凭据时走兼容路径
    if notify_hub_url or notify_hub_key:
        level, title = build_notifyhub_meta(args.event_type, context)
        success, reason = send_notifyhub_message(
            notify_hub_url=notify_hub_url,
            notify_hub_key=notify_hub_key,
            title=title,
            message_text=message_text,
            level=level,
            run_url=args.run_url,
            project="loon-rules",
            incident_key=incident_key if args.event_type == "workflow_run" else None,
            delivery_key=delivery_key,
        )
    elif bot_token or chat_id:
        success, reason = send_telegram_message(bot_token, chat_id, message_text)
    else:
        success, reason = send_telegram_message("", "", message_text)
    if not success:
        print(f"❌ 消息发送失败: {reason}")
        # 失败不更新已送达状态，且显式退出失败
        if delivery_key and reason == "DELIVERY_UNCERTAIN":
            dedup.mark_delivery(delivery_key, "unknown")
            if not dedup.save():
                print("[!] 投递未知账本未能保存。")
        sys.exit(1)

    # 4. 成功后更新已送达去重状态（仅常规故障，test/decision 不写入故障去重）
    if args.event_type == "workflow_run":
        dedup.mark_sent(alert_key)
        if delivery_key:
            dedup.mark_delivery(delivery_key, "sent")
        saved = dedup.save()
        if not saved and args.dedup_state_file:
            print("[!] 警告: 去重状态更新未成功写入文件")
            sys.exit(1)
        print(f"[✓] 故障状态已更新至去重账本: [{alert_key}]")

    print("[✓] 通知流程执行完毕。")
    sys.exit(0 if state_ok else 1)

if __name__ == "__main__":
    main()
