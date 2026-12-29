#!/usr/bin/env python3
"""用 Playwright + 模拟 Native 桥 对前端界面截图（仅用于开发预览，不进入 APK）。"""
import json
import os
import sys
from playwright.sync_api import sync_playwright

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ASSETS = os.path.join(ROOT, "assets", "index.html")
SHOTS = os.path.join(ROOT, "test-preview", "shots")
os.makedirs(SHOTS, exist_ok=True)

# ---------------- mock data ----------------
CARBON_MINE = {
    "strategies": [
        {"id": "c01", "name": ".豆神 v2.5 pro", "author": "豆包奶豆", "board": "heavy", "rank": 1, "board_rank": 1,
         "rating": 3123.089, "rating_sd": 55.296, "games": 48, "wins": 47, "draws": 0, "margin": 98227.8,
         "status": "active", "ranking_phase": "ladder", "ranking_verdict": "cap", "created": 1797655347,
         "description": "基于公开基座与自研搜索的最终版本。", "is_public": False},
        {"id": "c02", "name": "豆神 v4.2pro", "author": "豆包奶豆", "board": "light", "rank": 4, "board_rank": 1,
         "rating": 2819.52, "rating_sd": 41.3, "games": 75, "wins": 60, "draws": 2, "margin": 42130.5,
         "status": "active", "ranking_phase": "ladder", "ranking_verdict": "top", "created": 1797555347,
         "description": "", "is_public": False},
        {"id": "c03", "name": "m7 pm v4 full", "author": "豆包奶豆", "board": "heavy", "rank": 88, "board_rank": 65,
         "rating": 2262.41, "rating_sd": 28.4, "games": 269, "wins": 151, "draws": 4, "margin": 18820.2,
         "status": "active", "ranking_phase": "ladder", "ranking_verdict": "focus", "created": 1796555347,
         "description": "", "is_public": False},
        {"id": "c04", "name": "哈基米基准4", "author": "豆包奶豆", "board": "heavy", "rank": 132, "board_rank": 107,
         "rating": 2072.38, "rating_sd": 21.7, "games": 190, "wins": 98, "draws": 1, "margin": -1204.7,
         "status": "active", "ranking_phase": "ladder", "ranking_verdict": "low", "created": 1795555347,
         "description": "基准对照版本，用于观察不同地图上的稳定性。", "is_public": True},
        {"id": "c05", "name": "豆神 v3 测试版", "author": "豆包奶豆", "board": "light", "rank": None,
         "rating": 1608.2, "rating_sd": 74.5, "games": 22, "wins": 12, "draws": 0, "margin": 2210.0,
         "status": "active", "ranking_phase": "placement", "created": 1797690000,
         "description": "定位赛进行中。", "is_public": False},
        {"id": "c06", "name": "旧版豆包 v0.1", "author": "豆包奶豆", "board": "light", "rank": 210, "board_rank": 188,
         "rating": 1410.0, "rating_sd": 31.2, "games": 64, "wins": 20, "draws": 3, "margin": -15030.0,
         "status": "inactive", "ranking_phase": "ladder", "ranking_verdict": "withdrawn", "created": 1791555347,
         "description": "", "is_public": False}
    ]
}

MR_MINE = {
    "season": "20261030-native-v3", "size": "overall",
    "strategies": [
        {"id": "m01", "strategy_id": "m01", "name": "豆神-RTS v6", "author": "豆包奶豆", "rank": 18,
         "score": 2468.31, "sd": 33.8, "rating": 2502.11, "overall_score": 2468.31, "overall_rating": 2502.11,
         "overall_sd": 33.8, "games": 214, "wins": 142, "draws": 18, "phase": "ranked", "qualified": True,
         "status": "active", "created": 1796900000, "pending": 0,
         "description": "宏观运营 + 集火分配 + 小队集结，8×8 开局快攻。",
         "ratings": {
             "8": {"score": 2520.4, "sd": 41.2, "games": 70, "wins": 52, "draws": 5},
             "16": {"score": 2479.2, "sd": 39.5, "games": 72, "wins": 48, "draws": 7},
             "32": {"score": 2380.6, "sd": 44.1, "games": 72, "wins": 42, "draws": 6}
         }},
        {"id": "m02", "strategy_id": "m02", "name": "豆神-RTS v5.2", "author": "豆包奶豆", "rank": 46,
         "score": 2140.75, "sd": 29.4, "rating": 2170.15, "overall_score": 2140.75, "overall_rating": 2170.15,
         "overall_sd": 29.4, "games": 186, "wins": 110, "draws": 12, "phase": "ranked", "qualified": True,
         "status": "active", "created": 1795900000, "pending": 0, "description": "",
         "ratings": {
             "8": {"score": 2210.5, "sd": 36.1, "games": 62, "wins": 40, "draws": 3},
             "16": {"score": 2130.0, "sd": 35.0, "games": 62, "wins": 36, "draws": 5},
             "32": {"score": 2075.4, "sd": 38.3, "games": 62, "wins": 34, "draws": 4}
         }},
        {"id": "m03", "strategy_id": "m03", "name": "RTS 轻量探索", "author": "豆包奶豆", "rank": None,
         "score": 1502.4, "sd": 78.2, "rating": 1520.0, "games": 12, "wins": 6, "draws": 1,
         "phase": "placement", "qualified": False, "placement_done": 12, "placement_games": 18,
         "status": "active", "created": 1797689000, "pending": 0, "description": "定级中，首版轻量策略。",
         "ratings": {
             "8": {"score": 1520.0, "sd": 88.0, "games": 6, "wins": 3, "draws": 0},
             "16": {"score": 1498.0, "sd": 92.0, "games": 4, "wins": 2, "draws": 1},
             "32": {"score": 1480.0, "sd": 95.0, "games": 2, "wins": 1, "draws": 0}
         }},
        {"id": "m04", "strategy_id": "m04", "name": "老版本 v2", "author": "豆包奶豆", "rank": 172,
         "score": 1390.2, "sd": 31.5, "rating": 1380.0, "games": 88, "wins": 33, "draws": 8,
         "phase": "ranked", "qualified": True, "status": "inactive", "created": 1793900000,
         "pending": 0, "description": "", "ratings": {}}
    ]
}

MR_DEMO_RANKS = {
    "m01": {"overall": 18, "8": 12, "16": 21, "32": 24},
    "m02": {"overall": 46, "8": 41, "16": 52, "32": 44},
}


def build_mr_boards():
    """演示 mock：按真实接口结构为 overall / 8 / 16 / 32 四个榜分别生成行。"""
    boards = {k: [] for k in ("overall", "8", "16", "32")}
    for s in MR_MINE["strategies"]:
        ranks = MR_DEMO_RANKS.get(s["id"])
        if not ranks:
            continue
        for size in boards:
            row = dict(s)
            row["rank"] = ranks[size]
            if size != "overall":
                r = (s.get("ratings") or {}).get(size)
                if not r:
                    continue
                row["score"] = r["score"]
                row["rating"] = r.get("rating", r["score"])
                row["sd"] = r["sd"]
                row["games"] = r["games"]
                row["wins"] = r["wins"]
                row["draws"] = r["draws"]
            boards[size].append(row)
    return boards


MR_BOARDS_DEMO = build_mr_boards()

TANKS_MINE = {
    "season": "20261205-tanks-formal", "size": "overall",
    "strategies": [
        {"id": "t01", "name": "XFY-6PI01", "author": "豆包奶豆", "rank": 3, "rating": 1801.82, "sd": 14.2,
         "score": 1801.82, "games": 574, "wins": 210, "draws": 0, "average_match_score": 68.42,
         "overall_average_match_score": 68.42, "phase": "ranked", "qualified": True, "status": "active",
         "created": 1797000000, "description": "六人混战主策略：前期发育、后期收割。",
         "ratings": {
             "2": {"rating": 1912.4, "sd": 28.0, "games": 120, "wins": 80, "draws": 0, "average_match_score": 82.5},
             "4": {"rating": 1790.2, "sd": 21.0, "games": 210, "wins": 88, "draws": 0, "average_match_score": 70.1},
             "6": {"rating": 1705.6, "sd": 19.0, "games": 244, "wins": 42, "draws": 0, "average_match_score": 55.3}
         }},
        {"id": "t02", "name": "XFY-P2KQ02", "author": "豆包奶豆", "rank": 4, "rating": 1731.2, "sd": 13.1,
         "score": 1731.2, "games": 323, "wins": 118, "draws": 0, "average_match_score": 61.08,
         "phase": "ranked", "qualified": True, "status": "active", "created": 1796500000,
         "description": "", "ratings": {
             "2": {"rating": 1860.0, "sd": 26.5, "games": 90, "wins": 61, "draws": 0, "average_match_score": 78.2},
             "4": {"rating": 1720.3, "sd": 20.2, "games": 130, "wins": 52, "draws": 0, "average_match_score": 63.4},
             "6": {"rating": 1652.8, "sd": 18.4, "games": 103, "wins": 21, "draws": 0, "average_match_score": 51.9}
         }},
        {"id": "t03", "name": "XFY 新实验型", "author": "豆包奶豆", "rank": None, "rating": 1518.6, "sd": 64.2,
         "score": 1518.6, "games": 14, "wins": 5, "draws": 0, "average_match_score": 49.7,
         "phase": "placement", "qualified": False, "status": "active", "created": 1797691000,
         "description": "新坦克类型实验，定级中。", "ratings": {
             "2": {"rating": 1560.0, "sd": 70.0, "games": 6, "wins": 3, "draws": 0, "average_match_score": 55.0},
             "4": {"rating": 1500.0, "sd": 75.0, "games": 8, "wins": 2, "draws": 0, "average_match_score": 46.0}
         }},
        {"id": "t04", "name": "XFY 旧版侦察", "author": "豆包奶豆", "rank": 37, "rating": 1480.3, "sd": 16.4,
         "score": 1480.3, "games": 120, "wins": 32, "draws": 0, "average_match_score": 43.2,
         "phase": "ranked", "qualified": True, "status": "inactive", "created": 1795000000,
         "description": "", "ratings": {
             "2": {"rating": 1520.0, "sd": 30.0, "games": 60, "wins": 28, "draws": 0, "average_match_score": 52.0},
             "4": {"rating": 1470.0, "sd": 28.0, "games": 60, "wins": 18, "draws": 0, "average_match_score": 45.0}
         }}
    ]
}

PUBLIC_CARBON = {
    "strategies": [
        {"id": "p1", "name": "XFY Carbon 1", "author": "xiaofeiyu_ai", "board": "heavy", "rank": 12, "board_rank": 12,
         "rating": 2480.2, "rating_sd": 33.0, "games": 140, "wins": 84, "draws": 1, "margin": 12030.4,
         "status": "active", "ranking_phase": "ladder", "ranking_verdict": "focus", "created": 1795500000, "description": ""},
        {"id": "p2", "name": "Other Guy", "author": "someone", "board": "heavy", "rank": 13, "board_rank": 13,
         "rating": 2400.0, "rating_sd": 30.0, "games": 100, "wins": 50, "draws": 0, "margin": 100.0,
         "status": "active", "ranking_phase": "ladder", "ranking_verdict": "focus", "created": 1795500000, "description": ""}
    ],
    "extra": []
}
PUBLIC_MR = {
    "season": "20261030-native-v3", "size": "overall",
    "strategies": [
        {"id": "pm1", "strategy_id": "pm1", "name": "XFY Micro 1", "author": "xiaofeiyu_ai", "rank": 31,
         "score": 2233.4, "sd": 30.0, "rating": 2260.0, "games": 120, "wins": 70, "draws": 10,
         "phase": "ranked", "qualified": True, "status": "active", "created": 1795500000, "description": "",
         "ratings": {"8": {"score": 2300, "sd": 35, "games": 40, "wins": 26, "draws": 2},
                     "16": {"score": 2200, "sd": 34, "games": 40, "wins": 24, "draws": 4},
                     "32": {"score": 2180, "sd": 36, "games": 40, "wins": 20, "draws": 4}}}
    ]
}
PUBLIC_TANKS = {
    "season": "20261205-tanks-formal", "size": "overall",
    "strategies": [
        {"id": "pt1", "name": "XFY-6PI01", "author": "xiaofeiyu_ai", "rank": 3, "rating": 1801.8, "sd": 14.2,
         "score": 1801.8, "games": 574, "wins": 210, "draws": 0, "average_match_score": 68.4,
         "phase": "ranked", "qualified": True, "status": "active", "created": 1797000000, "description": "",
         "ratings": {"2": {"rating": 1912, "sd": 28, "games": 120, "wins": 80, "draws": 0},
                     "4": {"rating": 1790, "sd": 21, "games": 210, "wins": 88, "draws": 0},
                     "6": {"rating": 1705, "sd": 19, "games": 244, "wins": 42, "draws": 0}}}
    ]
}


def build_mock_js(user_name):
    session = {"csrf": "mockcsrf", "daily_limit": 10, "day": "2026-12-19", "remaining": 10, "used": 0,
               "user": ({"id": 7, "name": user_name} if user_name else None)}
    payloads = {
        "GET /api/session": session,
        "GET /api/mine": CARBON_MINE,
        "GET /api/leaderboard": PUBLIC_CARBON,
        "GET /api/microrts/seasons": {"current": "20261030-native-v3",
                                      "seasons": [{"id": "20261030-native-v3", "label": "当前规则"}]},
        "GET /api/tanks/strategies?size=overall": PUBLIC_TANKS,
    }
    return """
(function(){
  var payloads = %s;
  var MR_BOARDS_DEMO = %s;
  var store = {};
  window.Native = {
    request: function(id, method, path, body, csrf) {
      var key = method + ' ' + path;
      var data = payloads[key];
      if (path.indexOf('/api/microrts/strategies') === 0) {
        if (path.indexOf('mine=1') >= 0) data = %s;
        else {
          var sm = path.match(/[?&]size=([^&]+)/);
          var sz = sm ? decodeURIComponent(sm[1]) : 'overall';
          data = {season: '20261030-native-v3', size: sz, strategies: MR_BOARDS_DEMO[sz] || []};
        }
      }
      if (!data && path.indexOf('/api/tanks/strategies') === 0) {
        var isMine = path.indexOf('mine=1') >= 0;
        data = isMine ? %s : %s;
      }
      if (!data && key === 'GET /api/mine') data = %s;
      var status = 200;
      if (!data) { status = 404; data = {error: 'not mocked: ' + key}; }
      store[id] = JSON.stringify({status: status, body: JSON.stringify(data)});
      setTimeout(function(){ if (window.__nativeDone) window.__nativeDone(id); }, 30);
    },
    takeResult: function(id) { var r = store[id]; delete store[id]; return r; },
    clearSession: function(){},
    openUrl: function(u){ console.log('openUrl ' + u); }
  };
  window.__MOCK__ = true;
})();
""" % (json.dumps(payloads, ensure_ascii=False), json.dumps(MR_BOARDS_DEMO, ensure_ascii=False),
       json.dumps(MR_MINE, ensure_ascii=False),
       json.dumps(TANKS_MINE, ensure_ascii=False), json.dumps(PUBLIC_TANKS, ensure_ascii=False),
       json.dumps(CARBON_MINE, ensure_ascii=False))


def shot(page, name):
    path = os.path.join(SHOTS, name)
    page.screenshot(path=path, full_page=False)
    print("shot", path)


def new_context(browser, user_name, mobile=True):
    ctx = browser.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=2,
                              is_mobile=mobile, has_touch=mobile, locale="zh-CN")
    ctx.add_init_script(build_mock_js(user_name))
    return ctx


def main():
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True, executable_path=os.environ.get("CHROME_PATH", "/usr/local/bin/chromium"),
                                    args=["--allow-file-access-from-files", "--no-sandbox"])
        url = "file://" + ASSETS

        # 1) Welcome (not logged in)
        ctx = new_context(browser, None)
        page = ctx.new_page()
        page.on("console", lambda m: print("[console]", m.type, m.text) if m.type == "error" else None)
        page.on("pageerror", lambda e: print("[pageerror]", e))
        page.goto(url)
        page.wait_for_timeout(500)
        shot(page, "01_welcome.png")
        ctx.close()

        # 2) Logged-in (mine) - three game tabs
        ctx = new_context(browser, "豆包奶豆")
        page = ctx.new_page()
        page.on("pageerror", lambda e: print("[pageerror]", e))
        page.goto(url)
        page.wait_for_timeout(800)
        shot(page, "02_mine_carbon.png")

        page.click('.game-tab[data-tab="mr"]')
        page.wait_for_timeout(600)
        shot(page, "03_mine_mr.png")

        page.click('.game-tab[data-tab="tanks"]')
        page.wait_for_timeout(600)
        shot(page, "04_mine_tanks.png")

        # detail sheet: MR first card
        page.click('.game-tab[data-tab="mr"]')
        page.wait_for_timeout(300)
        page.click('.card')
        page.wait_for_timeout(500)
        shot(page, "05_detail_mr.png")
        page.click('#sheetBackdrop', position={"x": 20, "y": 20})
        page.wait_for_timeout(300)

        # detail carbon
        page.click('.game-tab[data-tab="carbon"]')
        page.wait_for_timeout(300)
        page.click('.card')
        page.wait_for_timeout(500)
        shot(page, "06_detail_carbon.png")
        page.click('#sheetBackdrop', position={"x": 20, "y": 20})
        page.wait_for_timeout(300)

        # account sheet (logged in)
        page.click('#accountBtn')
        page.wait_for_timeout(400)
        shot(page, "07_account_loggedin.png")
        page.click('#sheetBackdrop', position={"x": 20, "y": 20})
        page.wait_for_timeout(200)

        # sort toggle
        page.click('#sortBtn')
        page.wait_for_timeout(300)
        shot(page, "08_sorted_score.png")
        ctx.close()

        # 3) Account sheet (login form) from welcome
        ctx = new_context(browser, None)
        page = ctx.new_page()
        page.goto(url)
        page.wait_for_timeout(500)
        page.click('[data-welcome-act="login"]')
        page.wait_for_timeout(400)
        shot(page, "09_login_sheet.png")
        ctx.close()

        # 4) Public author lookup
        ctx = new_context(browser, None)
        page = ctx.new_page()
        page.on("pageerror", lambda e: print("[pageerror]", e))
        page.goto(url)
        page.wait_for_timeout(500)
        page.click('[data-welcome-act="public"]')
        page.wait_for_timeout(300)
        page.fill('#publicInput', 'xiaofeiyu_ai')
        page.click('#publicForm button[type="submit"]')
        page.wait_for_timeout(700)
        shot(page, "10_public_carbon.png")
        page.click('.game-tab[data-tab="tanks"]')
        page.wait_for_timeout(400)
        shot(page, "11_public_tanks.png")
        ctx.close()

        # 5) narrow phone 320px check
        ctx = browser.new_context(viewport={"width": 320, "height": 720}, device_scale_factor=2,
                                  is_mobile=True, has_touch=True, locale="zh-CN")
        ctx.add_init_script(build_mock_js("豆包奶豆"))
        page = ctx.new_page()
        page.goto(url)
        page.wait_for_timeout(700)
        shot(page, "12_narrow_320.png")
        page.click('.game-tab[data-tab="mr"]')
        page.wait_for_timeout(500)
        shot(page, "13_narrow_320_mr.png")
        page.click('.card')
        page.wait_for_timeout(500)
        shot(page, "14_narrow_detail_mr.png")
        ctx.close()

        browser.close()


if __name__ == "__main__":
    main()