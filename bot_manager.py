"""Bot 子进程管理器 — 启动/重试/停止/命令转发"""
import subprocess
import threading
import time
import queue
import urllib.request
import json as _json


class BotInstance:
    """单个 Bot 实例"""
    def __init__(self, bot_id, server_code, server_name, token, auth_url, bot_bin, auto_msg=None):
        self.id = bot_id
        self.server_code = server_code
        self.server_name = server_name
        self.token = token
        self.auth_url = auth_url
        self.bot_bin = bot_bin
        self.auto_msg = auto_msg
        self.status = "pending"
        self.retries = 0
        self.process = None
        self.log_queue = queue.Queue()
        self._stop = False

    def start(self):
        """启动子进程，非阻塞"""
        self.status = "running"
        self._stop = False
        self._switch_account()
        t = threading.Thread(target=self._run, daemon=True)
        t.start()
        # 进程启动后立刻通过stdin发送auto_msg(让bot在登录序列后立刻执行)
        if self.auto_msg:
            def _send_later():
                time.sleep(1)
                self.send(self.auto_msg)
            threading.Thread(target=_send_later, daemon=True).start()

    def _switch_account(self):
        """启动前切换活跃账号"""
        try:
            req = urllib.request.Request(
                f"{self.auth_url}/api/accounts/4/switch",
                method="POST",
                headers={"Authorization": f"Bearer {self.token}"}
            )
            urllib.request.urlopen(req, timeout=10)
        except Exception:
            pass

    def _run(self):
        max_retries = 3
        for attempt in range(max_retries):
            if self._stop:
                return
            self.retries = attempt + 1
            if attempt > 0:
                self._log(f"[重试] 第 {attempt + 1} 次尝试...")
                time.sleep(2)

            try:
                self.process = subprocess.Popen(
                    [self.bot_bin, self.token, self.server_code, self.auth_url],
                    stdin=subprocess.PIPE,
                    stdout=subprocess.PIPE,
                    stderr=subprocess.STDOUT,
                    text=True, bufsize=1
                )
                for line in iter(self.process.stdout.readline, ""):
                    if self._stop:
                        self.process.terminate()
                        return
                    line = line.rstrip()
                    if line:
                        self._log(line)
                    if "连接成功" in line or "在线" in line:
                        pass

                self.process.wait()
                if self._stop:
                    return
                if self.process.returncode != 0:
                    self._log(f"[进程退出] code={self.process.returncode}")
            except Exception as e:
                self._log(f"[异常] {e}")

        self.status = "failed"
        self._log("[失败] 超过最大重试次数")

    def send(self, text):
        """向 bot 发送文本"""
        if self.process and self.process.stdin and not self.process.stdin.closed:
            try:
                self.process.stdin.write(text + "\n")
                self.process.stdin.flush()
                return True
            except Exception:
                return False
        return False

    def stop(self):
        self._stop = True
        self.status = "stopped"
        if self.process:
            try:
                self.process.terminate()
            except Exception:
                pass

    def _log(self, msg):
        self.log_queue.put(f"[{self.server_code}] {msg}")


class BotManager:
    """Bot 池管理"""
    def __init__(self, token, auth_url, bot_bin):
        self.token = token
        self.auth_url = auth_url
        self.bot_bin = bot_bin
        self.instances = {}  # bot_id → BotInstance
        self._next_id = 0

    def _launch_one(self, bid, server_code, server_name, on_log=None, on_status=None, auto_msg=None):
        """启动单个 bot，返回 BotInstance"""
        bot = BotInstance(bid, server_code, server_name, self.token, self.auth_url, self.bot_bin, auto_msg)
        self.instances[bid] = bot

        def _fwd(b=bot, bid_=bid):
            while True:
                try:
                    msg = b.log_queue.get(timeout=1)
                    if on_log: on_log(bid_, msg)
                except queue.Empty:
                    if b.status in ("failed", "stopped"): break
        def _mon(b=bot, bid_=bid):
            while b.status == "pending": time.sleep(0.1)
            if on_status: on_status(bid_, b.status)
            while b.status == "running": time.sleep(1)
            if on_status: on_status(bid_, b.status)
            _fwd()

        bot.start()
        threading.Thread(target=_fwd, daemon=True).start()
        threading.Thread(target=_mon, daemon=True).start()
        return bot

    def send(self, bot_id, text):
        bot = self.instances.get(bot_id)
        if bot:
            return bot.send(text)
        return False

    def stop_bot(self, bot_id):
        bot = self.instances.get(bot_id)
        if bot:
            bot.stop()
            return True
        return False

    def stop_all(self):
        for b in self.instances.values():
            b.stop()
        self.instances.clear()
