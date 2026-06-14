"""Flask 主入口 — 1连接 2过滤 3搜索 4实例"""
import os, sys, threading, time
from flask import Flask, render_template, request, jsonify
from flask_socketio import SocketIO, emit
from filter import discover_stream
from bot_manager import BotManager

app = Flask(__name__)
socketio = SocketIO(app, cors_allowed_origins="*", async_mode="threading")
import platform as _platform
_m = _platform.machine().lower()
_s = _platform.system().lower()
if _s == "android":
    _bot_name = "prism-bot-android-arm64"
elif _s == "windows":
    _bot_name = "prism-bot-windows-amd64.exe"
elif _s == "linux" and _m in ("aarch64", "arm64"):
    _bot_name = "prism-bot-linux-arm64"
else:
    _bot_name = "prism-bot-linux-amd64"
BOT_BIN = os.path.join(os.path.dirname(os.path.abspath(__file__)), _bot_name)

mgr = None
task_running = False
_queue = []
_next_bot_id = 0
_page_count = 0
_found_count = 0
_launched_count = 0


@app.route("/")
def index():
    return render_template("index.html")


@app.route("/api/task/start", methods=["POST"])
def api_start():
    global task_running, mgr, _queue, _next_bot_id
    global _page_count, _found_count, _launched_count
    if task_running:
        return jsonify({"ok": False, "error": "已在运行"})
    data = request.get_json()
    token = data.get("token", "")
    auth = data.get("auth_url", "https://prism.adblanlu.qzz.io")
    cfg = data.get("config", {})
    auto_msg = data.get("auto_msg", "")
    if not token:
        return jsonify({"ok": False, "error": "缺少 token"})

    task_running = True
    _queue = []; _next_bot_id = 0
    _page_count = 0; _found_count = 0; _launched_count = 0
    mgr = BotManager(token, auth, BOT_BIN)

    def searcher():
        global _queue, _page_count, _found_count
        for s in discover_stream(cfg, token,
            progress_cb=lambda msg: socketio.emit("progress", {"msg": msg})):
            if not task_running: return
            _found_count += 1
            _queue.append(s)
            socketio.emit("queue_add", {
                "id": s["name"], "seq": _found_count,
                "name": s.get("server_name",""),
                "code": s["name"],
                "info": f"人数={s['player_count']} 赞={s.get('like_num',0)}",
                "owner": s.get("owner_name","") or str(s.get("owner_id","")),
                "likes": str(s.get("like_num","")),
                "players": str(s["player_count"]),
                "found": _found_count,
                "page": _page_count
            })
        socketio.emit("search_done", {})

    def launcher():
        global _queue, _next_bot_id, _launched_count
        _waiting = False
        while task_running:
            if not _queue:
                if not _waiting:
                    _waiting = True
                    socketio.emit("back_to_search", {})
                time.sleep(1)
                continue
            _waiting = False
            s = _queue.pop(0)
            _launched_count += 1
            code = s["name"]; name = s.get("server_name","")



            socketio.emit("instance_start", {
                "id": code, "code": code, "name": name, "n": _launched_count,
                "owner": s.get("owner_name","") or str(s.get("owner_id","")),
                "likes": str(s.get("like_num","")),
                "players": str(s["player_count"])
            })
            bot = mgr._launch_one(code, code, name,
                on_log=lambda cid, msg: socketio.emit("bot_log",
                    {"id": cid, "msg": msg}),
                on_status=lambda cid, st: socketio.emit("bot_status",
                    {"id": cid, "status": st, "code": code, "name": name})
            )
            if auto_msg:
                def _auto(b=bot, m=auto_msg):
                    time.sleep(8); b.send(m)
                threading.Thread(target=_auto, daemon=True).start()
            # 等待当前 bot 结束（自然结束或手动停止）再开下一个
            while bot.status in ("running", "pending") and task_running:
                time.sleep(2)
            socketio.emit("instance_done", {"id": code, "n": _launched_count})
        socketio.emit("all_done", {})

    threading.Thread(target=searcher, daemon=True).start()
    threading.Thread(target=launcher, daemon=True).start()
    return jsonify({"ok": True})


@app.route("/api/queue/add", methods=["POST"])
def queue_add():
    global _queue, _found_count
    data = request.get_json()
    code = data.get("code","").strip()
    if not code: return jsonify({"ok": False, "error": "需要服务器号"})
    # 创建一个简单server dict加入队列
    s = {"name": code, "server_name": code, "owner_id": "", "like_num": 0, "player_count": 0, "entity_id": ""}
    _queue.append(s)
    _found_count += 1
    socketio.emit("queue_add", {"id": code, "name": code, "code": code, "info": "手动添加", "owner": "", "likes": "?", "players": "?", "found": _found_count})
    return jsonify({"ok": True})

@app.route("/api/queue/remove", methods=["POST"])
def queue_remove():
    global _queue
    data = request.get_json()
    rid = data.get("id","")
    for i, s in enumerate(_queue):
        if s["name"] == rid:
            _queue.pop(i); break
    return jsonify({"ok": True})

@app.route("/api/task/stop", methods=["POST"])
def api_stop():
    global task_running, mgr, _queue
    task_running = False; _queue = []
    if mgr: mgr.stop_all()
    return jsonify({"ok": True})


@app.route("/api/bot/<bot_id>/command", methods=["POST"])
def api_command(bot_id):
    if not mgr: return jsonify({"ok": False})
    mgr.send(bot_id, request.get_json().get("text", ""))
    return jsonify({"ok": True})


@app.route("/api/bot/<bot_id>/stop", methods=["POST"])
def api_stop_bot(bot_id):
    if not mgr: return jsonify({"ok": False})
    mgr.stop_bot(bot_id)
    return jsonify({"ok": True})


if __name__ == "__main__":
    port = int(sys.argv[1]) if len(sys.argv) > 1 else 8080
    print(f"http://0.0.0.0:{port}")
    socketio.run(app, host="0.0.0.0", port=port, debug=False, allow_unsafe_werkzeug=True)
