import asyncio
import json
import os
import re
import threading
import time
from flask import Flask, request, redirect, url_for, session, render_template_string
from telethon import TelegramClient, events
from telethon.errors import SessionPasswordNeededError
from telethon.tl.functions.messages import SendReactionRequest
from telethon.tl.types import ReactionEmoji
from werkzeug.utils import secure_filename

app = Flask(__name__)
app.secret_key = "telegram_userbot_secret_key_change_me"

UPLOAD_FOLDER = os.path.join(os.path.dirname(os.path.abspath(__file__)), "uploads")
os.makedirs(UPLOAD_FOLDER, exist_ok=True)
CONFIG_FILE = "config.json"
SESSION_NAME = "my_userbot_session"

loop = asyncio.new_event_loop()
client = None
auth_state = {
    "api_id": None,
    "api_hash": None,
    "phone": None,
    "phone_code_hash": None,
    "logged_in": False
}

DEFAULT_CONFIG = {
    "reply_text_on": False,
    "reply_text": "Chào bạn, mình đang bận xíu sẽ phản hồi sau nhé!",
    "reply_photo_on": False,
    "reply_photo_text": "Cảm ơn bạn đã nhắn tin!",
    "reply_photo_path": "",
    "auto_heart_on": False,
    "auto_broadcast_on": False,
    "broadcast_link": "",
    "broadcast_delay": 300
}

def load_config():
    if not os.path.exists(CONFIG_FILE):
        save_config(DEFAULT_CONFIG)
        return DEFAULT_CONFIG.copy()
    with open(CONFIG_FILE, "r", encoding="utf-8") as f:
        return json.load(f)

def save_config(cfg):
    with open(CONFIG_FILE, "w", encoding="utf-8") as f:
        json.dump(cfg, f, ensure_ascii=False, indent=4)

def parse_telegram_link(link):
    m_pub = re.match(r"https?://t\.me/([a-zA-Z0-9_]+)/(\d+)", link.strip())
    if m_pub:
        return m_pub.group(1), int(m_pub.group(2))
    m_priv = re.match(r"https?://t\.me/c/(\d+)/(\d+)", link.strip())
    if m_priv:
        return int("-100" + m_priv.group(1)), int(m_priv.group(2))
    return None, None

def register_handlers(tg_client):
    @tg_client.on(events.NewMessage(incoming=True))
    async def handler(event):
        cfg = load_config()

        # 1. Auto thả tim
        if cfg.get("auto_heart_on"):
            try:
                await tg_client(SendReactionRequest(
                    peer=event.chat_id,
                    msg_id=event.id,
                    reaction=[ReactionEmoji(emoticon="❤")]
                ))
            except Exception:
                pass

        # 2. Auto reply tin nhắn riêng
        if event.is_private:
            if cfg.get("reply_photo_on") and cfg.get("reply_photo_path") and os.path.exists(cfg["reply_photo_path"]):
                await event.reply(cfg.get("reply_photo_text", ""), file=cfg["reply_photo_path"])
            elif cfg.get("reply_text_on") and cfg.get("reply_text"):
                await event.reply(cfg["reply_text"])

async def broadcast_worker():
    global client
    while True:
        cfg = load_config()
        if client and auth_state["logged_in"] and cfg.get("auto_broadcast_on"):
            link = cfg.get("broadcast_link", "").strip()
            source_chat, msg_id = parse_telegram_link(link)

            if source_chat and msg_id:
                try:
                    source_msg = await client.get_messages(source_chat, ids=msg_id)
                    if source_msg:
                        dialogs = await client.get_dialogs()
                        for d in dialogs:
                            if d.is_group:
                                try:
                                    perms = await client.get_permissions(d.id, "me")
                                    if perms.send_messages:
                                        await client.send_message(d.id, source_msg)
                                        await asyncio.sleep(5)
                                except Exception:
                                    continue
                except Exception as e:
                    print(f"[Broadcast Error]: {e}")

            delay = max(60, int(cfg.get("broadcast_delay", 300)))
            await asyncio.sleep(delay)
        else:
            await asyncio.sleep(5)

def run_async(coro):
    return asyncio.run_coroutine_threadsafe(coro, loop).result()

HTML_TEMPLATE = """
<!DOCTYPE html>
<html lang="vi">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>Telegram Userbot Control Panel</title>
    <style>
        * { box-sizing: border-box; font-family: 'Segoe UI', Tahoma, Geneva, Verdana, sans-serif; }
        body { background: #0f172a; color: #f8fafc; margin: 0; padding: 20px; display: flex; justify-content: center; align-items: center; min-height: 100vh; }
        .card { background: #1e293b; border-radius: 12px; padding: 28px; width: 100%; max-width: 540px; box-shadow: 0 10px 30px rgba(0,0,0,0.4); }
        h2 { margin-top: 0; color: #38bdf8; text-align: center; }
        .alert { padding: 10px 14px; border-radius: 8px; margin-bottom: 16px; font-size: 14px; }
        .alert-ok { background: #064e3b; color: #a7f3d0; }
        .alert-err { background: #7f1d1d; color: #fecaca; }
        label { display: block; margin-bottom: 6px; font-size: 14px; color: #cbd5e1; font-weight: 500; }
        input[type="text"], input[type="password"], input[type="number"], textarea {
            width: 100%; padding: 10px 12px; border-radius: 8px; border: 1px solid #334155;
            background: #0f172a; color: #fff; margin-bottom: 14px; font-size: 14px;
        }
        textarea { resize: vertical; min-height: 70px; }
        input[type="file"] { margin-bottom: 14px; color: #cbd5e1; }
        .btn { width: 100%; padding: 12px; border: none; border-radius: 8px; font-size: 15px; font-weight: bold; cursor: pointer; background: #0284c7; color: #fff; transition: 0.2s; }
        .btn:hover { background: #0369a1; }
        .btn-danger { background: #dc2626; margin-top: 10px; }
        .btn-danger:hover { background: #b91c1c; }
        .section { background: #0f172a; padding: 14px; border-radius: 10px; margin-bottom: 16px; border: 1px solid #334155; }
        .switch-row { display: flex; justify-content: space-between; align-items: center; margin-bottom: 10px; }
        .switch-row span { font-weight: 600; color: #e2e8f0; }
        input[type="checkbox"] { width: 18px; height: 18px; accent-color: #38bdf8; cursor: pointer; }
        small { color: #94a3b8; display: block; margin-top: -10px; margin-bottom: 10px; }
    </style>
</head>
<body>
<div class="card">
    <h2>Telegram Userbot</h2>

    {% if msg %}<div class="alert alert-ok">{{ msg }}</div>{% endif %}
    {% if err %}<div class="alert alert-err">{{ err }}</div>{% endif %}

    {% if step == 'login' %}
        <form method="post">
            <input type="hidden" name="action" value="send_otp">
            <label>API ID</label>
            <input type="text" name="api_id" required placeholder="VD: 12345678">

            <label>API Hash</label>
            <input type="text" name="api_hash" required placeholder="VD: a1b2c3d4e5f6...">

            <label>Số điện thoại (kèm mã vùng)</label>
            <input type="text" name="phone" required placeholder="VD: +84912345678">

            <button type="submit" class="btn">Gửi mã OTP</button>
        </form>

    {% elif step == 'otp' %}
        <form method="post">
            <input type="hidden" name="action" value="verify_otp">
            <label>Nhập mã OTP từ Telegram</label>
            <input type="text" name="otp" required placeholder="VD: 12345">

            {% if need_2fa %}
                <label>Mật khẩu 2FA</label>
                <input type="password" name="password" placeholder="Nhập mật khẩu cấp 2">
            {% endif %}

            <button type="submit" class="btn">Xác nhận đăng nhập</button>
        </form>

    {% else %}
        <form method="post" enctype="multipart/form-data">
            <input type="hidden" name="action" value="save_config">

            <div class="section">
                <div class="switch-row">
                    <span>Reply chỉ sử dụng tin nhắn</span>
                    <input type="checkbox" name="reply_text_on" {% if cfg.reply_text_on %}checked{% endif %}>
                </div>
                <textarea name="reply_text" placeholder="Nội dung reply...">{{ cfg.reply_text }}</textarea>
            </div>

            <div class="section">
                <div class="switch-row">
                    <span>Reply tin nhắn + ảnh</span>
                    <input type="checkbox" name="reply_photo_on" {% if cfg.reply_photo_on %}checked{% endif %}>
                </div>
                <textarea name="reply_photo_text" placeholder="Chú thích đi kèm ảnh...">{{ cfg.reply_photo_text }}</textarea>
                <label>Upload ảnh mới:</label>
                <input type="file" name="reply_photo" accept="image/*">
                {% if cfg.reply_photo_path %}
                    <small>Đang dùng ảnh: {{ cfg.reply_photo_path.split('/')[-1].split('\\\\')[-1] }}</small>
                {% endif %}
            </div>

            <div class="section">
                <div class="switch-row" style="margin-bottom:0;">
                    <span>Auto tim tin nhắn (❤)</span>
                    <input type="checkbox" name="auto_heart_on" {% if cfg.auto_heart_on %}checked{% endif %}>
                </div>
            </div>

            <div class="section">
                <div class="switch-row">
                    <span>Auto rải tin nhắn vào nhóm</span>
                    <input type="checkbox" name="auto_broadcast_on" {% if cfg.auto_broadcast_on %}checked{% endif %}>
                </div>
                <label>Link tin nhắn Telegram cần rải:</label>
                <input type="text" name="broadcast_link" value="{{ cfg.broadcast_link }}" placeholder="https://t.me/ten_channel/123">
                <label>Thời gian chờ giữa mỗi vòng rải (giây, tối thiểu 60):</label>
                <input type="number" name="broadcast_delay" min="60" value="{{ cfg.broadcast_delay }}">
            </div>

            <button type="submit" class="btn">Lưu cấu hình</button>
        </form>

        <form method="post">
            <input type="hidden" name="action" value="logout">
            <button type="submit" class="btn btn-danger">Đăng xuất</button>
        </form>
    {% endif %}
</div>
</body>
</html>
"""

@app.route("/", methods=["GET", "POST"])
def index():
    global client
    msg = ""
    err = ""
    cfg = load_config()

    if request.method == "POST":
        action = request.form.get("action")

        if action == "send_otp":
            try:
                api_id = int(request.form["api_id"])
                api_hash = request.form["api_hash"].strip()
                phone = request.form["phone"].strip()

                async def _send():
                    global client
                    if client:
                        await client.disconnect()
                    client = TelegramClient(SESSION_NAME, api_id, api_hash, loop=loop)
                    await client.connect()
                    if await client.is_user_authorized():
                        auth_state["logged_in"] = True
                        register_handlers(client)
                        return True
                    res = await client.send_code_request(phone)
                    auth_state["api_id"] = api_id
                    auth_state["api_hash"] = api_hash
                    auth_state["phone"] = phone
                    auth_state["phone_code_hash"] = res.phone_code_hash
                    return False

                already = run_async(_send())
                if already:
                    session["step"] = "main"
                    msg = "Đã tự động đăng nhập lại phiên cũ!"
                else:
                    session["step"] = "otp"
                    msg = "Đã gửi mã OTP về Telegram của bạn!"
            except Exception as e:
                err = f"Lỗi: {e}"

        elif action == "verify_otp":
            code = request.form.get("otp", "").strip()
            password = request.form.get("password", "").strip()

            async def _verify():
                if not client:
                    raise Exception("Chưa khởi tạo phiên đăng nhập")
                try:
                    await client.sign_in(
                        phone=auth_state["phone"],
                        code=code,
                        phone_code_hash=auth_state["phone_code_hash"]
                    )
                except SessionPasswordNeededError:
                    if not password:
                        return "NEED_2FA"
                    await client.sign_in(password=password)
                auth_state["logged_in"] = True
                register_handlers(client)
                return "OK"

            try:
                res = run_async(_verify())
                if res == "NEED_2FA":
                    session["need_2fa"] = True
                    err = "Tài khoản bật 2FA, vui lòng nhập mật khẩu cấp 2"
                else:
                    session["step"] = "main"
                    session.pop("need_2fa", None)
                    msg = "Đăng nhập thành công!"
            except Exception as e:
                err = f"Xác thực thất bại: {e}"

        elif action == "save_config":
            photo_path = cfg.get("reply_photo_path", "")
            file = request.files.get("reply_photo")
            if file and file.filename:
                filename = f"reply_{int(time.time())}_{secure_filename(file.filename)}"
                save_path = os.path.join(UPLOAD_FOLDER, filename)
                file.save(save_path)
                photo_path = save_path

            cfg = {
                "reply_text_on": "reply_text_on" in request.form,
                "reply_text": request.form.get("reply_text", ""),
                "reply_photo_on": "reply_photo_on" in request.form,
                "reply_photo_text": request.form.get("reply_photo_text", ""),
                "reply_photo_path": photo_path,
                "auto_heart_on": "auto_heart_on" in request.form,
                "auto_broadcast_on": "auto_broadcast_on" in request.form,
                "broadcast_link": request.form.get("broadcast_link", "").strip(),
                "broadcast_delay": max(60, int(request.form.get("broadcast_delay", 300)))
            }
            save_config(cfg)
            msg = "Đã lưu và áp dụng cấu hình!"

        elif action == "logout":
            async def _logout():
                if client:
                    await client.log_out()
                auth_state["logged_in"] = False
            try:
                run_async(_logout())
            except Exception:
                pass
            session.clear()
            return redirect(url_for("index"))

    step = "main" if auth_state["logged_in"] else session.get("step", "login")
    return render_template_string(
        HTML_TEMPLATE,
        step=step,
        cfg=cfg,
        msg=msg,
        err=err,
        need_2fa=session.get("need_2fa", False)
    )

def start_loop():
    asyncio.set_event_loop(loop)
    loop.create_task(broadcast_worker())
    loop.run_forever()

if __name__ == "__main__":
    threading.Thread(target=start_loop, daemon=True).start()
    print("Mở trình duyệt truy cập: http://127.0.0.1:8080")
    app.run(host="127.0.0.1", port=8080, debug=False)

