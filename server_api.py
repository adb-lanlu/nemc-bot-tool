"""Prism Phoenix API 封装 — 服务器列表/搜索/详情/玩家"""
import requests

BASE = "https://prism.adblanlu.qzz.io"

def _get(path, params, token, retries=3):
    params["login_token"] = token
    for attempt in range(retries):
        try:
            r = requests.get(f"{BASE}{path}", params=params, timeout=15)
            r.raise_for_status()
            return r.json()
        except Exception:
            if attempt == retries - 1:
                raise
            import time
            time.sleep(1)

def list_servers(sort_type, offset, token):
    """获取服务器列表（每页30条）"""
    return _get("/api/phoenix/server/list", {
        "sort_type": sort_type, "order_type": 0, "offset": offset
    }, token)

def search_servers(keyword, offset, token):
    """按关键词搜索服务器"""
    return _get("/api/phoenix/server/search", {
        "keyword": keyword, "offset": offset
    }, token)

def get_players(server_id, token):
    """获取服务器内玩家列表"""
    return _get("/api/phoenix/server/players", {
        "server_id": server_id, "offset": 0, "length": 50
    }, token)

def get_owner(uid, token):
    """通过UID获取用户资料（昵称等）"""
    return _get("/api/phoenix/server/owner", {"uid": uid}, token)
