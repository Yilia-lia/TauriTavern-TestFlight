#!/usr/bin/env python3
# -*- coding: utf-8 -*-
import os
import re
import json
import time
import random
import smtplib
from pathlib import Path
from email.mime.text import MIMEText
from email.header import Header

import requests

JOIN_URL = "https://testflight.apple.com/join/gpqAdeTm"
STATE_FILE = Path("tf_state.json")

SMTP_SERVER = "smtp.qq.com"
SMTP_PORT = 465
SMTP_USER = os.environ.get("SMTP_USER", "")
SMTP_AUTH = os.environ.get("SMTP_AUTH", "")
NOTIFY_TO = os.environ.get("NOTIFY_TO", "") or SMTP_USER

UAS = [
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36",
    "Mozilla/5.0 (iPhone; CPU iPhone OS 17_4 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.4 Mobile/15E148 Safari/604.1",
]


def fetch_html(url, retries=3):
    headers = {
        "User-Agent": random.choice(UAS),
        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
        "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8",
        "Cache-Control": "no-cache",
    }
    err = None
    for _ in range(retries):
        try:
            r = requests.get(url, headers=headers, timeout=20)
            if r.status_code == 200:
                return r.text
            err = f"HTTP {r.status_code}"
        except Exception as e:
            err = str(e)
        time.sleep(2 + random.random() * 3)
    raise RuntimeError(f"fetch failed: {err}")


def detect_state(html):
    if re.search(r"版本的测试员已满|This beta is full", html, re.I):
        return "full"
    if re.search(
        r"目前不接受任何新测试员|isn['’]t accepting any new testers|is not accepting any new testers",
        html, re.I,
    ):
        return "closed"
    if re.search(r"开始测试|加入\s*Beta|Start Testing|Join the Beta|Join Beta", html, re.I):
        return "open"
    if re.search(r"beta link is invalid|链接无效", html, re.I):
        return "invalid"
    return "unknown"


def send_email(subject, body):
    msg = MIMEText(body, "plain", "utf-8")
    msg["From"] = Header(SMTP_USER)
    msg["To"] = Header(NOTIFY_TO)
    msg["Subject"] = Header(subject, "utf-8")
    with smtplib.SMTP_SSL(SMTP_SERVER, SMTP_PORT) as s:
        s.login(SMTP_USER, SMTP_AUTH)
        s.sendmail(SMTP_USER, [NOTIFY_TO], msg.as_string())
    print("邮件发送成功")


def load_state():
    if STATE_FILE.exists():
        try:
            return json.loads(STATE_FILE.read_text())
        except Exception:
            return {}
    return {}


def main():
    html = fetch_html(JOIN_URL)
    state = detect_state(html)
    now = time.strftime("%Y-%m-%d %H:%M:%S")
    print(f"[{now}] state={state}")

    prev = load_state()
    last = prev.get("last_state")

    if state != last:
        if state == "open":
            subject = "🎉 TestFlight 已开放名额"
            body = f"链接已开放测试名额，请尽快加入。\n\n链接: {JOIN_URL}\n时间: {now}"
        elif state == "full":
            subject = "⚠️ TestFlight 已满员"
            body = f"当前满员。\n链接: {JOIN_URL}\n时间: {now}"
        elif state == "closed":
            subject = "⚠️ TestFlight 暂停申请"
            body = f"当前暂停接受新测试员。\n链接: {JOIN_URL}\n时间: {now}"
        elif state == "invalid":
            subject = "❌ TestFlight 链接失效"
            body = f"链接已失效。\n链接: {JOIN_URL}\n时间: {now}"
        else:
            subject = f"TestFlight 状态变化: {last} → {state}"
            body = f"链接: {JOIN_URL}\n时间: {now}\n状态: {state}"

        try:
            send_email(subject, body)
        except Exception as e:
            print(f"邮件发送失败: {e}")

        prev["last_state"] = state
        prev["updated_at"] = now
        STATE_FILE.write_text(json.dumps(prev, ensure_ascii=False, indent=2))
    else:
        print("状态未变化，跳过通知")


if __name__ == "__main__":
    main()
