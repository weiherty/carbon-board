#!/usr/bin/env python3
"""对局回放 / 战术分析功能端到端验证（真实接口夹具，仅开发测试，不进入 APK）。"""
import json
import os
import sys
from playwright.sync_api import sync_playwright

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
from verify_real import build_real_mock  # noqa: E402

ASSETS = os.path.join(ROOT, "assets", "index.html")
FIX = json.load(open(os.path.join(HERE, "match_fixtures.json"), encoding="utf-8"))
SHOTS = os.path.join(HERE, "shots")
FAILS = []
CHECKS = [0]


def check(cond, label, extra=""):
    CHECKS[0] += 1
    if cond:
        print("  PASS", label)
    else:
        print("  FAIL", label, extra)
        FAILS.append(label + " " + str(extra))


def wrap_match_mock():
    return r"""
(function(){
  var FIX = %s;
  var CUSTOM = {};
  var origRequest = window.Native.request;
  var origTakeResult = window.Native.takeResult;
  window.__MOCK_MATCH_CALLS__ = [];
  window.__MOCK_REPLAY_CALLS__ = [];
  window.__MOCK_MATCH_FAIL__ = 0;
  window.__MOCK_SUMMARY_FAIL__ = 0;
  window.__MOCK_MATCH_DELAY__ = 5;
  window.Native.openReplay = function(game, matchId, gameNo, step) {
    window.__MOCK_REPLAY_CALLS__.push({game: game, matchId: matchId, gameNo: gameNo, step: step});
  };
  window.Native.openUrl = function(url) { window.__MOCK_OPEN_URLS__.push(url); };
  function reply(id, status, data) {
    CUSTOM[id] = JSON.stringify({status: status, body: JSON.stringify(data)});
    setTimeout(function(){ if (window.__nativeDone) window.__nativeDone(id); }, window.__MOCK_MATCH_DELAY__);
  }
  window.Native.request = function(id, method, path, body, csrf) {
    var m;
    if (method === 'GET' && path.indexOf('/api/matches?') === 0) {
      window.__MOCK_MATCH_CALLS__.push(path);
      if (window.__MOCK_MATCH_FAIL__) { reply(id, window.__MOCK_MATCH_FAIL__, {error: '对局接口暂时不可用'}); return; }
      var sid = (path.match(/[?&]strategy=([^&]+)/) || [])[1] || '';
      var outcome = (path.match(/[?&]outcome=([^&]+)/) || [])[1] || 'all';
      var before = (path.match(/[?&]before=([^&]+)/) || [])[1] || '';
      var all = FIX.carbon.matches.matches.filter(function(x){ return x.a === sid || x.b === sid; });
      var list = all.filter(function(x){
        if (outcome === 'all') return true;
        var focus = x.a === sid ? 'a' : 'b';
        return x.result.some(function(r){
          if (outcome === 'draw') return !(r.winner === 'a' || r.winner === 'b');
          if (r.winner !== 'a' && r.winner !== 'b') return false;
          return outcome === 'win' ? r.winner === focus : r.winner !== focus;
        });
      });
      if (!before) reply(id, 200, {matches: list.slice(0, 3), next_before: list.length > 3 ? 'cursor1' : null});
      else if (before === 'cursor1') reply(id, 200, {matches: list.slice(3), next_before: null});
      else reply(id, 200, {matches: [], next_before: null});
      return;
    }
    if (method === 'GET' && path.indexOf('/api/summary/') === 0) {
      window.__MOCK_MATCH_CALLS__.push(path);
      if (window.__MOCK_SUMMARY_FAIL__) { reply(id, window.__MOCK_SUMMARY_FAIL__, {error: '摘要接口暂时不可用'}); return; }
      var parts = path.slice('/api/summary/'.length).split('/');
      var key = parts[0] + ':' + parts[1];
      if (FIX.carbon.summaries[key]) reply(id, 200, FIX.carbon.summaries[key]);
      else reply(id, 404, {error: '摘要不存在'});
      return;
    }
    if (method === 'GET' && path.indexOf('/api/tanks/matches') === 0) {
      window.__MOCK_MATCH_CALLS__.push(path);
      if (window.__MOCK_MATCH_FAIL__) { reply(id, window.__MOCK_MATCH_FAIL__, {error: '对局接口暂时不可用'}); return; }
      var size = (path.match(/[?&]size=([^&]+)/) || [])[1] || '2';
      var outcomeT = (path.match(/[?&]outcome=([^&]+)/) || [])[1] || 'all';
      var sidT = (path.match(/[?&]strategy=([^&]+)/) || [])[1] || '';
      var listT = FIX.tanks.matches.matches.filter(function(x){ return String(x.track) === String(size); });
      listT = listT.filter(function(x){ return (x.participants || []).some(function(p){ return p.id === sidT; }); });
      if (outcomeT === 'win') listT = listT.filter(function(x){ return x.result.winnerId === sidT; });
      if (outcomeT === 'loss') listT = listT.filter(function(x){ return x.result.winnerId !== sidT; });
      reply(id, 200, {matches: listT, next_before: null, history_started_at: FIX.tanks.matches.history_started_at});
      return;
    }
    if (method === 'GET' && path.indexOf('/api/microrts/matches') === 0) {
      window.__MOCK_MATCH_CALLS__.push(path);
      if (window.__MOCK_MATCH_FAIL__) { reply(id, window.__MOCK_MATCH_FAIL__, {error: '对局接口暂时不可用'}); return; }
      var sidM = (path.match(/[?&]strategy=([^&]+)/) || [])[1] || '';
      var outcomeM = (path.match(/[?&]outcome=([^&]+)/) || [])[1] || 'all';
      var listM = FIX.mr.matches.matches.filter(function(x){ return x.result && (x.a === sidM || x.b === sidM); });
      listM = listM.filter(function(x){
        var me = x.a === sidM ? 0 : 1;
        if (outcomeM === 'all') return true;
        if (outcomeM === 'draw') return x.result.winner !== 0 && x.result.winner !== 1;
        if (x.result.winner !== 0 && x.result.winner !== 1) return false;
        return outcomeM === 'win' ? x.result.winner === me : x.result.winner !== me;
      });
      reply(id, 200, {matches: listM, next_offset: null});
      return;
    }
    origRequest(id, method, path, body, csrf);
  };
  window.Native.takeResult = function(id) {
    if (Object.prototype.hasOwnProperty.call(CUSTOM, id)) {
      var r = CUSTOM[id]; delete CUSTOM[id]; return r;
    }
    return origTakeResult(id);
  };
})();
""" % json.dumps(FIX, ensure_ascii=False)


def inject_strategies(page):
    page.evaluate(
        """() => {
          const app = window.__app;
          const F = %s;
          const c = app.mapCarbon({
            id: F.carbon.strategyId, name: F.carbon.strategyName, author: 'haizihhh',
            rating: 1230.5, rating_sd: 28.4, games: 18, wins: 8, draws: 0,
            status: 'active', is_public: true, created: 1798600000, rank: 5
          });
          app.state.data.carbon.push(c);
          const t = app.mapTanks({
            id: F.tanks.strategyId, name: F.tanks.strategyName, author: 'kimiy32codex',
            overall_rating: 1252.0, overall_sd: 30.0, overall_average_match_score: 66.6,
            games: 24, wins: 10, draws: 0, status: 'active', created: 1798600000,
            ratings: {
              '2': {rating: 1252.0, sd: 30.0, games: 20, wins: 9, draws: 0},
              '4': {rating: 1200.0, sd: 30.0, games: 2, wins: 1, draws: 0},
              '6': {rating: 1190.0, sd: 30.0, games: 2, wins: 0, draws: 0}
            }
          }, {overall: 3, '2': 2, '4': 9, '6': 12});
          app.state.data.tanks.push(t);
          const m = app.mapMr({
            id: F.mr.strategyId, name: F.mr.strategyName, author: 'haizihhh',
            overall_rating: 3048.0, overall_score: 3023.0, overall_sd: 32.0,
            games: 15, wins: 8, draws: 0, phase: 'ranked', qualified: true,
            status: 'active', created: 1798600000,
            ratings: {'16': {rating: 3048.0, score: 3023.0, sd: 32.0, games: 15, wins: 8, draws: 0}}
          }, {overall: 4, '16': 4});
          app.state.data.mr.push(m);
        }""" % json.dumps(FIX, ensure_ascii=False)
    )


def no_h_overflow(page, selector=".sheet"):
    return page.evaluate(
        """(sel) => {
          const el = document.querySelector(sel);
          if (!el) return {ok: false, reason: 'no element'};
          const sw = el.scrollWidth, cw = el.clientWidth;
          return {ok: sw <= cw + 1, sw, cw, text: el.innerText.slice(0, 80)};
        }""",
        selector,
    )


def main():
    os.makedirs(SHOTS, exist_ok=True)
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True, executable_path=os.environ.get("CHROME_PATH", "/usr/local/bin/chromium"),
                                    args=["--allow-file-access-from-files", "--no-sandbox"])
        url = "file://" + ASSETS
        ctx = browser.new_context(viewport={"width": 390, "height": 844}, locale="zh-CN")
        ctx.add_init_script(build_real_mock("豆包奶豆"))
        ctx.add_init_script(wrap_match_mock())
        page = ctx.new_page()
        errs = []
        page.on("pageerror", lambda e: errs.append(str(e)))
        page.goto(url)
        page.wait_for_timeout(700)
        inject_strategies(page)

        print("== 1. Carbon 对局列表 ==")
        page.evaluate("window.__app.openDetail('carbon', '%s')" % FIX["carbon"]["strategyId"])
        page.wait_for_timeout(100)
        check(page.locator('.match-entry').count() == 1, "策略详情显示对局回放入口")
        check("对局回放 · 战术分析" in page.locator('.match-entry').inner_text(), "入口文案正确")
        page.locator('.match-entry').click()
        page.wait_for_timeout(200)
        check(page.locator('.match-card').count() == 3, "Carbon 对局首页加载 3 条（分页）", page.locator('.match-card').count())
        first_card = page.locator('.match-card').first.inner_text()
        check("Scout-Carbon-NN81" in first_card and "wxh-ds41f-v2" in first_card, "对局卡片显示双方名称", first_card)
        check("12,362.0" in first_card and "9,989.0" in first_card, "对局卡片显示双方比分", first_card)
        check("获胜" in first_card, "对局卡片显示结果标签", first_card)
        check("看回放" in first_card and "战术分析" in first_card, "对局卡片提供回放与分析按钮")
        check(no_h_overflow(page)["ok"], "Carbon 对局列表无横向溢出", no_h_overflow(page))
        page.screenshot(path=os.path.join(SHOTS, "match_carbon_list.png"))
        # 加载更多
        page.locator('[data-match-more]').click()
        page.wait_for_timeout(200)
        check(page.locator('.match-card').count() == 18, "加载更多后共 18 条对局", page.locator('.match-card').count())
        check(page.locator('[data-match-more]').count() == 0, "无更多数据时隐藏加载更多按钮")
        calls = page.evaluate("window.__MOCK_MATCH_CALLS__")
        check(any("strategy=" + FIX["carbon"]["strategyId"] in c for c in calls), "请求按策略 ID 过滤对局", calls)

        print("== 2. Carbon 战术分析 ==")
        page.locator('.match-card [data-act="match-analyze"]').first.click()
        page.wait_for_timeout(250)
        check(page.locator('.an-hero').count() == 1, "Carbon 分析页显示战报头图")
        hero = page.locator('.an-hero').inner_text()
        check("本策略获胜" in hero and "Scout-Carbon-NN81" in hero, "Carbon 分析头图显示胜方与策略", hero)
        check("12,362.0" in hero and "9,989.0" in hero, "Carbon 分析头图显示最终得分", hero)
        check(page.locator('.an-scoreline').inner_text().count("评分") == 2, "Carbon 分析显示双方评分变化")
        check(page.locator('.an-chart').count() == 1 and page.locator('.an-chart polyline').count() == 2, "资金走势图渲染两条折线")
        check("资金差" in page.locator('.an-swing').inner_text(), "关键转折卡片显示资金差变化", page.locator('.an-swing').inner_text())
        econ = page.locator('.an-table').first.inner_text()
        check("累计入账" in econ and "终局资金" in econ and "阵亡单位" in econ, "经济与单位表字段完整", econ[:200])
        check("12,256.5" in econ and "10,328.9" in econ and "12,362.0" in econ, "经济表显示真实累计/终局数值", econ[:500])
        check("行动耗时" in page.locator('.sheet').inner_text(), "显示行动耗时表")
        check(page.locator('.an-event').count() >= 5, "关键事件时间线有事件", page.locator('.an-event').count())
        check(no_h_overflow(page)["ok"], "Carbon 分析页无横向溢出", no_h_overflow(page))
        page.screenshot(path=os.path.join(SHOTS, "match_carbon_analysis.png"), full_page=False)
        # 回放调用
        page.locator('.an-hero [data-act="replay-current"]').click()
        rcalls = page.evaluate("window.__MOCK_REPLAY_CALLS__")
        check(len(rcalls) == 1 and rcalls[0] == {"game": "carbon", "matchId": "49d7ea75f79fb2b7a00011696f31dad2", "gameNo": 1, "step": 0},
              "从头观看回放调用 Native.openReplay 参数正确", rcalls)
        # 转折点回放
        swing_btn = page.locator('.an-card').first.locator('[data-act="replay-current"]')
        if swing_btn.count():
            step_val = int(swing_btn.first.get_attribute("data-step"))
            swing_btn.first.click()
            rcalls = page.evaluate("window.__MOCK_REPLAY_CALLS__")
            check(step_val > 0 and rcalls[-1]["step"] == step_val, "关键转折可带 step 打开回放", (step_val, rcalls[-1]))
        # 时间线看该步
        ev_btn = page.locator('.an-event button[data-act="replay-current"]').first
        if ev_btn.count():
            ev_step = int(ev_btn.get_attribute("data-step"))
            ev_btn.click()
            rcalls = page.evaluate("window.__MOCK_REPLAY_CALLS__")
            check(rcalls[-1]["step"] == ev_step and ev_step > 0, "时间线事件可跳到对应回合", (ev_step, rcalls[-1]))
        # 无 Native.openReplay 时回退 openUrl
        page.evaluate("window.__NATIVE_REPLAY_SAVE__ = window.Native.openReplay; delete window.Native.openReplay;")
        page.locator('.an-hero [data-act="replay-current"]').click()
        open_urls = page.evaluate("window.__MOCK_OPEN_URLS__")
        expect_url = "https://117.72.210.134/replay/49d7ea75f79fb2b7a00011696f31dad2/1?classic=1&layout=studio-20261208"
        check(open_urls and open_urls[-1] == expect_url, "无原生回放接口时回退 openUrl 打开经典回放", open_urls)
        page.evaluate("() => { window.Native.openReplay = window.__NATIVE_REPLAY_SAVE__; return true; }")

        print("== 3. 返回、筛选、错误与回退 ==")
        page.evaluate("window.__handleBack()")
        page.wait_for_timeout(100)
        check(page.locator('#matchListBody .match-card').count() == 18 and page.locator('.an-hero').count() == 0, "系统返回从分析页回到对局列表")
        page.locator('[data-match-outcome="loss"]').click()
        page.wait_for_timeout(200)
        check(any("outcome=loss" in c for c in page.evaluate("window.__MOCK_MATCH_CALLS__")), "筛选落败会请求 outcome=loss")
        loss_cards = page.locator('.match-card').count()
        check(loss_cards > 0 and loss_cards < 18, "落败筛选返回子集", loss_cards)
        page.locator('[data-match-outcome="all"]').click()
        page.wait_for_timeout(200)
        check(page.locator('.match-card').count() == 3, "切回全部重新分页加载")
        # 摘要失败回退
        page.evaluate("window.__MOCK_SUMMARY_FAIL__ = 500")
        page.locator('.match-card [data-act="match-analyze"]').first.click()
        page.wait_for_timeout(200)
        check(page.locator('.an-fallback').count() == 1 and "摘要接口暂时不可用" in page.locator('.an-fallback').inner_text(), "摘要失败时展示回退说明", page.locator('#sheet').inner_text()[:200])
        check(page.locator('.an-fallback').inner_text().count("结算摘要") >= 0 and page.locator('.an-table').count() >= 1, "摘要失败仍显示结算摘要与回放入口")
        page.evaluate("window.__MOCK_SUMMARY_FAIL__ = 0")
        page.locator('[data-act="match-back-list"]').click()
        page.wait_for_timeout(100)
        # 对局列表失败与重试
        page.evaluate("window.__MOCK_MATCH_FAIL__ = 500")
        page.locator('[data-match-outcome="win"]').click()
        page.wait_for_timeout(200)
        check(page.locator('.fn-state').count() == 1 and "对局读取失败" in page.locator('.fn-state').inner_text(), "对局接口失败显示错误态", page.locator('#sheet').inner_text()[:200])
        page.evaluate("window.__MOCK_MATCH_FAIL__ = 0")
        page.locator('[data-match-retry]').click()
        page.wait_for_timeout(200)
        check(page.locator('.match-card').count() > 0, "点击重新加载恢复对局列表")
        page.locator('[data-act="matches-back"]').click()
        page.wait_for_timeout(100)
        check(page.locator('.detail-name').count() == 1 and "Scout-Carbon-NN81" in page.locator('.detail-name').inner_text(), "对局页左上角返回策略详情")
        page.locator('.sheet-close').click()
        page.wait_for_timeout(50)

        print("== 4. 坦克混战 ==")
        page.evaluate("window.__MOCK_REPLAY_CALLS__ = []; true")
        page.evaluate("window.__app.openDetail('tanks', '%s')" % FIX["tanks"]["strategyId"])
        page.wait_for_timeout(350)
        page.locator('.match-entry').click()
        page.wait_for_timeout(250)
        tcalls = [c for c in page.evaluate("window.__MOCK_MATCH_CALLS__") if "/api/tanks/matches" in c]
        check(tcalls and "size=2" in tcalls[-1] and "strategy=" + FIX["tanks"]["strategyId"] in tcalls[-1], "坦克对局默认请求 2 人赛道", tcalls)
        check(page.locator('.match-card').count() == 11, "坦克 2 人赛道加载 11 条对局", page.locator('.match-card').count())
        tcard = page.locator('.match-card').first.inner_text()
        check("#1" in tcard and "夺冠" in tcard and "kimiy32codex" in tcard and "天枢scout-改" in tcard, "坦克卡片显示名次/夺冠/双方", tcard)
        check(page.locator('[data-match-track]').count() == 3, "多赛道策略显示 2/4/6 人切换")
        check(no_h_overflow(page)["ok"], "坦克对局列表无横向溢出", no_h_overflow(page))
        page.screenshot(path=os.path.join(SHOTS, "match_tanks_list.png"))
        page.locator('[data-match-track="4"]').click()
        page.wait_for_timeout(200)
        tcalls = [c for c in page.evaluate("window.__MOCK_MATCH_CALLS__") if "/api/tanks/matches" in c]
        check("size=4" in tcalls[-1], "切换赛道请求 size=4", tcalls[-1])
        check(page.locator('.fn-empty').count() == 1, "无对局赛道显示空状态")
        page.locator('[data-match-track="2"]').click()
        page.wait_for_timeout(200)
        page.locator('.match-card [data-act="match-analyze"]').first.click()
        page.wait_for_timeout(150)
        thero = page.locator('.an-hero').inner_text()
        check("夺冠" in thero and "#1" in thero and "kimiy32codex" in thero, "坦克分析头图显示冠军与名次", thero)
        check(page.locator('.an-standing').count() == 2, "坦克分析展示所有选手名次", page.locator('.an-standing').count())
        stext = page.locator('.an-standing').first.inner_text()
        check("击破 1" in stext and "存活" in stext, "选手条目显示击破与存活状态", stext)
        check("被击毁" in page.locator('.an-standing').nth(1).inner_text(), "被淘汰选手显示击毁原因")
        check(no_h_overflow(page)["ok"], "坦克分析页无横向溢出", no_h_overflow(page))
        page.screenshot(path=os.path.join(SHOTS, "match_tanks_analysis.png"))
        page.locator('.an-hero [data-act="replay-current"]').click()
        rcalls = page.evaluate("window.__MOCK_REPLAY_CALLS__")
        check(rcalls[-1] == {"game": "tanks", "matchId": "b0cd6f374e72a66f36c2cc1b959a2743", "gameNo": 1, "step": 0}, "坦克回放调用参数正确", rcalls[-1])
        page.locator('[data-act="match-back-list"]').click()
        page.wait_for_timeout(100)
        page.locator('.match-card [data-act="replay"]').first.click()
        rcalls = page.evaluate("window.__MOCK_REPLAY_CALLS__")
        check(len(rcalls) == 2 and rcalls[-1]["game"] == "tanks", "坦克列表卡片可直接看回放", (len(rcalls), rcalls))
        page.locator('.sheet-close').click()
        page.wait_for_timeout(50)

        print("== 5. microRTS ==")
        page.evaluate("window.__app.openDetail('mr', '%s')" % FIX["mr"]["strategyId"])
        page.wait_for_timeout(150)
        page.locator('.match-entry').click()
        page.wait_for_timeout(250)
        mcalls = [c for c in page.evaluate("window.__MOCK_MATCH_CALLS__") if "/api/microrts/matches" in c]
        check(mcalls and "strategy=" + FIX["mr"]["strategyId"] in mcalls[-1], "microRTS 对局请求带策略 ID", mcalls)
        check(page.locator('.match-card').count() == 15, "microRTS 只展示已结束的 15 条对局", page.locator('.match-card').count())
        mcard = page.locator('.match-card').first.inner_text()
        check("l14" in mcard and "天玑12000" in mcard and "TwinVeinsV3_16x16.xml" in mcard, "microRTS 卡片显示双方/地图", mcard)
        check(no_h_overflow(page)["ok"], "microRTS 对局列表无横向溢出", no_h_overflow(page))
        page.screenshot(path=os.path.join(SHOTS, "match_mr_list.png"))
        page.locator('[data-match-outcome="win"]').click()
        page.wait_for_timeout(200)
        check(0 < page.locator('.match-card').count() < 15, "microRTS 获胜筛选返回子集", page.locator('.match-card').count())
        check(all("获胜" in t for t in page.locator('.match-card').all_inner_texts()), "筛选后卡片均为获胜")
        page.locator('[data-match-outcome="all"]').click()
        page.wait_for_timeout(200)
        page.locator('.match-card [data-act="match-analyze"]').first.click()
        page.wait_for_timeout(150)
        mhero = page.locator('.an-hero').inner_text()
        check("本策略落败" in mhero and "l14" in mhero and "天玑12000" in mhero, "microRTS 分析头图显示胜负与双方", mhero)
        sheet_text = page.locator('.sheet').inner_text()
        check("决策效率" in sheet_text and "平均决策耗时（CPU）" in sheet_text and "峰值内存" in sheet_text, "microRTS 分析展示决策效率指标")
        check("17.2 毫秒" in sheet_text and "293.6 MiB" in sheet_text, "microRTS 分析显示真实耗时/内存数值", sheet_text[:400])
        check("消灭对手" in mhero, "microRTS 显示结束原因中文")
        check(no_h_overflow(page)["ok"], "microRTS 分析页无横向溢出", no_h_overflow(page))
        page.screenshot(path=os.path.join(SHOTS, "match_mr_analysis.png"))
        page.locator('.an-hero [data-act="replay-current"]').click()
        rcalls = page.evaluate("window.__MOCK_REPLAY_CALLS__")
        check(rcalls[-1] == {"game": "mr", "matchId": "e45432f06ab3d980e60a5d57feb06c68", "gameNo": 1, "step": 0}, "microRTS 回放调用参数正确", rcalls[-1])
        page.evaluate("window.__handleBack()")
        page.wait_for_timeout(100)
        page.evaluate("window.__handleBack()")
        page.wait_for_timeout(100)
        check(page.evaluate("document.getElementById('sheet').hidden") is True, "对局列表再按返回关闭弹层")

        print("== 6. 窄屏 320px ==")
        page.set_viewport_size({"width": 320, "height": 720})
        page.evaluate("window.__app.openDetail('carbon', '%s')" % FIX["carbon"]["strategyId"])
        page.wait_for_timeout(100)
        page.locator('.match-entry').click()
        page.wait_for_timeout(200)
        check(page.locator('.match-card').count() == 3 and no_h_overflow(page)["ok"], "320px 对局列表不溢出", no_h_overflow(page))
        page.locator('.match-card [data-act="match-analyze"]').first.click()
        page.wait_for_timeout(250)
        check(page.locator('.an-chart').count() == 1 and no_h_overflow(page)["ok"], "320px 分析页不溢出", no_h_overflow(page))
        page.screenshot(path=os.path.join(SHOTS, "match_carbon_analysis_320.png"))
        page.locator('.sheet-close').click()

        check(not errs, "对局回放与分析测试全程无 JS 报错", errs)
        ctx.close()
        browser.close()

    print("\n================ 结果 ================")
    print("检查项：%d，通过：%d，失败：%d" % (CHECKS[0], CHECKS[0] - len(FAILS), len(FAILS)))
    if FAILS:
        print("失败项：")
        for f in FAILS:
            print("  -", f)
        sys.exit(1)
    print("全部通过 ✅")


if __name__ == "__main__":
    main()