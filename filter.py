"""过滤引擎：流式产出，逐条报告"""
from server_api import list_servers, get_players, get_owner


def _s(s): return s[:20] if len(s) > 20 else s


def matches(server, cfg):
    likes = int(server.get("like_num", 0))
    players = int(server.get("player_count", 0))
    min_lv = int(server.get("min_level", 0))
    name = server.get("server_name", "")
    pwd = server.get("has_pwd", "0")

    if pwd != "0" and cfg.get("no_password"):
        return False, "有密码"
    if cfg.get("likes_min") is not None and likes < cfg["likes_min"]:
        return False, f"点赞{likes}<{cfg['likes_min']}"
    if cfg.get("likes_max") is not None and likes > cfg["likes_max"]:
        return False, f"点赞{likes}>{cfg['likes_max']}"
    if cfg.get("players_min") is not None and players < cfg["players_min"]:
        return False, f"人数{players}<{cfg['players_min']}"
    if cfg.get("players_max") is not None and players > cfg["players_max"]:
        return False, f"人数{players}>{cfg['players_max']}"
    if cfg.get("min_level_max") is not None and min_lv > cfg["min_level_max"]:
        return False, f"等级{min_lv}>{cfg['min_level_max']}"
    if cfg.get("owner_include") and cfg["owner_include"] not in name:
        return False, f"服主名不含'{cfg['owner_include']}'"
    if cfg.get("owner_exclude") and cfg["owner_exclude"] in name:
        return False, f"服主名含'{cfg['owner_exclude']}'"
    return True, ""


def lookup_owner_name(server, token):
    """用轻量端点获取服主名"""
    try:
        resp = get_owner(server["owner_id"], token)
        u = resp.get("user", {})
        if u and u.get("nickname"):
            server["owner_name"] = u["nickname"]
    except Exception:
        pass


def check_owner_online(server, token) -> bool:
    """检查服主是否在线（需要拉玩家列表）"""
    sid = server["entity_id"]
    owner_id = str(server["owner_id"])
    try:
        resp = get_players(sid, token)
        for p in resp.get("players", []):
            uid = str(p.get("user_id", "")).strip('"')
            if uid == owner_id:
                server["owner_name"] = p.get("name", "") or server.get("owner_name", "")
                return p.get("is_online", False)
    except Exception:
        pass
    return False


def discover_stream(cfg, token, progress_cb=None):
    offset = 0
    sort_type = cfg.get("sort_type", 1)
    verify = cfg.get("verify_owner_online", False)
    seen = set()

    while True:
        page = offset // 30 + 1
        if progress_cb:
            progress_cb(f"--- 第 {page} 页 ---")
        resp = list_servers(sort_type, offset, token)
        servers = resp.get("servers", [])
        if not servers:
            if progress_cb:
                progress_cb("已到最后一页")
            break
        for s in servers:
            code = s["name"]
            if code in seen:
                continue
            seen.add(code)
            name = _s(s.get("server_name", ""))
            info = f"[{code}] {name} 人数={s['player_count']} 赞={s['like_num']} Lv={s.get('min_level',0)}"
            if s.get("status") != 1:
                if progress_cb:
                    progress_cb(f"✗ {info} [离线]")
                continue
            ok, reason = matches(s, cfg)
            if not ok:
                if progress_cb:
                    progress_cb(f"✗ {info} [{reason}]")
                continue
            # 用轻量端点获取服主名
            lookup_owner_name(s, token)
            # 校验服主在线（仅当verify=true）
            if verify:
                if not check_owner_online(s, token):
                    if progress_cb:
                        progress_cb(f"✗ {info} [服主不在线]")
                    continue
            if progress_cb:
                progress_cb(f"✓ {info} [匹配!]")
            yield s
        offset += 30
