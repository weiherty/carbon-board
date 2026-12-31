#!/usr/bin/env python3
"""用真实官网响应夹具（real_fixture.json）验证前端映射 + 渲染逻辑（仅用于开发验证，不进入 APK）。"""
import json
import os
import sys
from playwright.sync_api import sync_playwright

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ASSETS = os.path.join(ROOT, "assets", "index.html")

def read_version_name():
    with open(os.path.join(ROOT, "version.properties"), encoding="utf-8") as f:
        for line in f:
            if line.strip().startswith("VERSION_NAME="):
                return line.strip().split("=", 1)[1]
    raise RuntimeError("VERSION_NAME missing in version.properties")

APP_VERSION = read_version_name()
HERE = os.path.dirname(os.path.abspath(__file__))
SHOTS = os.path.join(HERE, "shots")
FIXTURE = json.load(open(os.path.join(HERE, "real_fixture.json"), encoding="utf-8"))
MRV2 = json.load(open(os.path.join(HERE, "mr_v2_fixture.json"), encoding="utf-8"))
TANKSV2 = json.load(open(os.path.join(HERE, "tanks_v2_fixture.json"), encoding="utf-8"))
CARBON_DISPLAY = json.load(open(os.path.join(HERE, "carbon_display_fixture.json"), encoding="utf-8"))
CARBON_TIMING = json.load(open(os.path.join(HERE, "carbon_timing_fixture.json"), encoding="utf-8"))
CARBON_SPEED = json.load(open(os.path.join(HERE, "carbon_speed_fixture.json"), encoding="utf-8"))
CAREER = json.load(open(os.path.join(HERE, "career_fixtures.json"), encoding="utf-8"))
FORTNIGHT = json.load(open(os.path.join(HERE, "fortnight_fixtures.json"), encoding="utf-8"))
AVATAR_FIX = json.load(open(os.path.join(HERE, "avatar_fixtures.json"), encoding="utf-8"))
# 坦克多人局名次分布样本：counts[r-1] = 第 r 名次数；与 ratings 中 games/wins 对齐
TANK_HISTORY_PLAN = {
    "f5c3bf1bafb171c2a190d0ef68f2fca5": {  # 公开榜 XFY-6PI01：4人 133 局/49 胜，6人 376 局/203 胜
        "4": [49, 24, 27, 33],
        "6": [203, 50, 40, 30, 28, 25],
    },
    "efdbd43539d0e87d873ebca2d709b0d8": {  # 我的 XFY-6PJ05：4人 2 局/1 胜，6人 2 局/1 胜
        "4": [1, 0, 1, 0],
        "6": [1, 0, 0, 1, 0, 0],
    },
    "0e05d9d1c598bebec66249e440b9bea3": {  # 我的 XFY-6PJ01：4人 2 局/0 胜，6人 2 局/2 胜
        "4": [0, 0, 0, 2],
        "6": [2, 0, 0, 0, 0, 0],
    },
}

FAILS = []
CHECKS = [0]


def check(cond, label, extra=""):
    CHECKS[0] += 1
    if cond:
        print("  PASS", label)
    else:
        print("  FAIL", label, extra)
        FAILS.append(label + " " + str(extra))


def approx(a, b, tol=1e-6):
    return a is not None and b is not None and abs(a - b) <= tol


def build_real_mock(user_name):
    """模拟 MainActivity 的 window.Native 桥：按真实接口路径返回真实夹具数据。"""
    quota = {"daily_limit": 10, "day": "2026-12-23", "quota_scope": "shared", "remaining": 10, "used": 0}
    fx = FIXTURE
    mock_js = """
(function(){
  var FIX = %s;
  var FIX_MR = %s;
  var FIX_TANKS = %s;
  var FIX_DISPLAY = %s;
  var FIX_TIMING = %s;
  var FIX_SPEED = %s;
  var FIX_CAREER = %s;
  var FIX_FORTNIGHT = %s;
  var FIX_DT = %s;
  var TANK_HISTORY_PLAN = %s;
  var USER = %s;
  var quota = %s;
  var FIX_AVATAR = %s;
  var imageStore = {};
  var fileStore = {};
  var updateStore = {};
  var downloadStore = {};
  window.__MOCK_UPDATE_CALLS__ = {check: 0, download: 0, install: 0};
  window.__MOCK_APP_VERSION__ = %s;
  window.__MOCK_UPDATE_RESULT__ = {
    ok: true, currentVersion: window.__MOCK_APP_VERSION__, latestVersion: window.__MOCK_APP_VERSION__, tagName: 'v' + window.__MOCK_APP_VERSION__,
    hasUpdate: false, apkSize: 0, htmlUrl: 'https://github.com/weiherty/carbon-board/releases/latest',
    notes: '', publishedAt: ''
  };
  window.__MOCK_DOWNLOAD_RESULT__ = null;
  window.__MOCK_INSTALL_RESULT__ = {ok: true, installer: true};
  window.__MOCK_UPDATE_DELAY__ = 5;
  window.__MOCK_DOWNLOAD_DELAY__ = 8;
  window.__MOCK_INSTALL_DELAY__ = 5;
  window.__MOCK_UPDATE_PROGRESS__ = [20, 60, 100];
  window.__MOCK_DOWNLOAD_SOURCE_CALLS__ = [];
  window.__MOCK_DOWNLOAD_SOURCE_RESULT__ = null;
  window.__MOCK_DOWNLOAD_SOURCE_DELAY__ = 5;
  window.__MOCK_QUOTA__ = quota;
  window.__MOCK_AVATARS__ = JSON.parse(JSON.stringify(FIX_AVATAR.avatars));
  window.__MOCK_AVATAR_IMAGES__ = Object.assign({}, FIX_AVATAR.images);
  window.__MOCK_TANK_HISTORY_REQUESTS__ = [];
  window.__MOCK_TANK_HISTORY_FAIL__ = false;
  window.__MOCK_TANK_HISTORY_DELAY__ = null;
  window.__MOCK_CARBON_TIMING_FAIL__ = false;
  window.__MOCK_CARBON_BOARD_FAIL__ = false;
  window.__MOCK_CARBON_SPEED_FAIL__ = false;
  window.__MOCK_CAREER_FAIL__ = 0;
  window.__MOCK_CAREER_REQUESTS__ = [];
  window.__MOCK_CAREER_MORE_HONORS__ = false;
  window.__MOCK_FORTNIGHT_FAIL__ = 0;
  window.__MOCK_FORTNIGHT_REQUESTS__ = [];
  window.__MOCK_FORTNIGHT_DELAY__ = 0;
  window.__MOCK_DECISION_FAIL__ = false;
  window.__MOCK_DECISION_REQUESTS__ = [];
  window.__MOCK_AVATAR_FAIL__ = false;
  window.__MOCK_AVATAR_INDEX_REQUESTS__ = [];
  window.__MOCK_AVATAR_IMAGE_REQUESTS__ = [];
  window.__MOCK_AVATAR_IMAGE_FAIL__ = false;
  window.__MOCK_AVATAR_IMAGE_DELAY__ = 5;
  window.__MOCK_PICK_REQUESTS__ = [];
  window.__MOCK_PICK_RESULT__ = null;
  window.__MOCK_PICK_DELAY__ = 5;
  window.__MOCK_FILE_CLEARED__ = [];
  window.__MOCK_PREPARE_COUNT__ = 0;
  window.__MOCK_SUBMIT_CALLS__ = [];
  window.__MOCK_SUBMIT_DONE__ = [];
  window.__MOCK_SUBMIT_FAIL__ = null;
  window.__MOCK_SUBMIT_DELAY__ = 5;
  var store = {};
  // 模拟真实 /api/mine：rank 是分榜位置（light 策略取轻量榜名次，heavy 策略取旧大模型榜位置；App 不应拿它当综合排名）
  var MINE_CARBON = JSON.parse(JSON.stringify(FIX.carbon.strategies)).map(function(r) {
    var m = JSON.parse(JSON.stringify(r));
    m.rank = m.board_rank;
    delete m.board_rank;
    return m;
  });
  var MINE_MR = JSON.parse(JSON.stringify(FIX_MR.mine.strategies));
  var MINE_TANKS = JSON.parse(JSON.stringify(FIX_TANKS.mine.strategies));
  window.__MOCK_POSTS__ = [];
  window.__MOCK_FAIL_NEXT__ = null;
  window.__MOCK_POST_DELAY__ = 0;
  window.__MOCK_THEME__ = null;
  window.__MOCK_OPEN_URLS__ = [];
  function handleAction(prefix, list, method, path, body, csrf) {
    var re = new RegExp('^' + prefix + '/strategies/([^/]+)/(delete|visibility|suspend|resume)$');
    var m = path.match(re);
    if (!m) return null;
    window.__MOCK_POSTS__.push({method: method, path: path, body: body, csrf: csrf});
    if (window.__MOCK_FAIL_NEXT__) {
      var f = window.__MOCK_FAIL_NEXT__; window.__MOCK_FAIL_NEXT__ = null;
      return {status: f.status, data: {error: f.error || ''}};
    }
    var sid = decodeURIComponent(m[1]), op = m[2], idx = -1;
    for (var i = 0; i < list.length; i++) if (String(list[i].id) === sid) { idx = i; break; }
    if (idx < 0) return {status: 404, data: {error: '策略不存在'}};
    if (op === 'delete') {
      list.splice(idx, 1);
    } else if (op === 'suspend') {
      list[idx].status = 'suspended';
    } else if (op === 'resume') {
      list[idx].status = 'active';
    } else {
      var b = JSON.parse(body || '{}');
      list[idx].is_public = !!b.is_public;
    }
    return {status: 200, data: {ok: true}};
  }
  function handleChallenge(prefix, list, method, path, body, csrf) {
    if (path !== prefix + '/challenge') return null;
    window.__MOCK_POSTS__.push({method: method, path: path, body: body, csrf: csrf});
    if (window.__MOCK_FAIL_NEXT__) {
      var f = window.__MOCK_FAIL_NEXT__; window.__MOCK_FAIL_NEXT__ = null;
      return {status: f.status, data: {error: f.error || ''}};
    }
    var b = JSON.parse(body || '{}'), sid = String(b.id || ''), idx = -1;
    for (var i = 0; i < list.length; i++) if (String(list[i].id) === sid) { idx = i; break; }
    if (idx < 0) return {status: 404, data: {error: '策略不存在'}};
    if (list[idx].status && list[idx].status !== 'active') return {status: 400, data: {error: '只有参赛中的策略可以追加评测'}};
    if (list[idx].pending_request) return {status: 400, data: {error: '已有追加评测申请正在处理中'}};
    list[idx].pending_request = true;
    return {status: 200, data: {ok: true}};
  }
  function tankMatchesRow(sid) {
    var i;
    for (i = 0; i < MINE_TANKS.length; i++) if (String(MINE_TANKS[i].id) === sid) return MINE_TANKS[i];
    for (var k in FIX_TANKS.boards) {
      var rows = FIX_TANKS.boards[k] || [];
      for (i = 0; i < rows.length; i++) if (String(rows[i].id) === sid) return rows[i];
    }
    return null;
  }
  function tankHistoryCounts(sid, size) {
    var p = TANK_HISTORY_PLAN[sid] && TANK_HISTORY_PLAN[sid][size];
    if (p) return p.slice();
    var row = tankMatchesRow(sid);
    var rt = row && row.ratings ? row.ratings[size] : null;
    var games = rt ? Number(rt.games || 0) : 0;
    var wins = rt ? Number(rt.wins || 0) : 0;
    if (size === '2') return [wins, Math.max(0, games - wins)];
    var n = Number(size), counts = [wins], rem = Math.max(0, games - wins), parts = n - 1;
    for (var r = 2; r <= n; r++) counts.push(Math.floor(rem / parts) + ((r - 2) < (rem %% parts) ? 1 : 0));
    return counts;
  }
  function tankHistoryRanks(sid, size) {
    var counts = tankHistoryCounts(sid, size), ranks = [];
    for (var r = 1; r <= counts.length; r++) for (var i = 0; i < counts[r - 1]; i++) ranks.push(r);
    return ranks;
  }
  function tankHistoryPage(path) {
    var q = {};
    path.replace(/[?&]([^=&]+)=([^&]*)/g, function (_, k, v) { q[decodeURIComponent(k)] = decodeURIComponent(v); });
    var size = String(q.size || '4'), sid = String(q.strategy || '');
    var ranks = tankHistoryRanks(sid, size), offset = q.before ? (parseInt(q.before, 10) || 0) : 0;
    var pageSize = 30, sliceRanks = ranks.slice(offset, offset + pageSize);
    var matches = sliceRanks.map(function (rank, idx) {
      return {
        id: sid + '-' + size + '-' + (offset + idx), track: Number(size), state: 'done', evaluation_kind: 'ladder',
        participants: [{id: sid, seat: 0}, {id: 'opp-' + idx, seat: 1}],
        result: {time: 60, standings: [{id: sid, rank: rank, kills: 0, tankType: 'scout'}, {id: 'opp-' + idx, rank: rank === 1 ? 2 : 1, kills: 0, tankType: 'scout'}]}
      };
    });
    return {matches: matches, next_before: offset + pageSize < ranks.length ? String(offset + pageSize) : null, history_started_at: 1796405060};
  }
  function careerSelf(param) {
    var src = JSON.parse(JSON.stringify(FIX_CAREER[param]));
    src.public = false;
    src.name = USER ? USER.name : src.name;
    if (!src.versions || !src.versions.length) {
      var hist = src.history || [], picks = [], step = Math.max(1, Math.ceil(hist.length / 5));
      for (var i = 0; i < hist.length; i += step) picks.push(hist[i]);
      if (hist.length && picks[picks.length - 1] !== hist[hist.length - 1]) picks.push(hist[hist.length - 1]);
      src.versions = picks.map(function(h, idx) {
        return {name: src.name + ' v' + (idx + 1), entered: h.t - 60 + idx,
                score: h.score, scoreAt: h.t, scoreMode: 'settled',
                rank: h.rank, rankAt: h.t, rankMode: 'replay'};
      });
    }
    if (!src.submissions || !src.submissions.length) {
      src.submissions = (src.versions || []).slice(-5).reverse().map(function(v) {
        return {name: v.name, created: v.entered};
      });
    }
    if (window.__MOCK_CAREER_MORE_HONORS__ && src.badges && src.badges.records) {
      var honors = src.badges.records.honors || [];
      honors.push({board: 'overall', period: '2026-10-15', rank: 12, score: 3201.2, name: src.name});
      honors.push({board: 'overall', period: '2026-10-01', rank: 20, score: 3050.0, name: src.name});
      src.badges.records.honors = honors;
    }
    return src;
  }
  function nowSession(){
    return {csrf:'mockcsrf-real', daily_limit: quota.daily_limit, day: quota.day, quota_scope: quota.quota_scope,
            remaining: quota.remaining, used: quota.used, user: USER};
  }
  function mockCompleteUpload(id, kind, payload) {
    var status = 200, data = {ok: true};
    if (window.__MOCK_SUBMIT_FAIL__) {
      var f = window.__MOCK_SUBMIT_FAIL__;
      window.__MOCK_SUBMIT_FAIL__ = null;
      status = f.status || 0;
      data = {error: f.error || ''};
    } else {
      quota.remaining = Math.max(0, quota.remaining - 1);
      quota.used = quota.used + 1;
      data = {ok: true};
    }
    window.__MOCK_SUBMIT_DONE__.push({kind: kind, status: status, payload: payload});
    store[id] = JSON.stringify({status: status, body: JSON.stringify(data)});
    var delay = window.__MOCK_SUBMIT_DELAY__ != null ? window.__MOCK_SUBMIT_DELAY__ : 5;
    setTimeout(function(){ if (window.__nativeDone) window.__nativeDone(id); }, delay);
  }
  window.Native = {
    request: function(id, method, path, body, csrf) {
      var status = 200, data = null;
      if (method === 'GET' && path === '/api/session') data = nowSession();
      else if (method === 'GET' && path === '/api/avatars') {
        window.__MOCK_AVATAR_INDEX_REQUESTS__.push(path);
        if (window.__MOCK_AVATAR_FAIL__) { status = 503; data = {error:'头像索引暂时不可用'}; }
        else data = {avatars: window.__MOCK_AVATARS__};
      }
      else if (method === 'GET' && path.indexOf('/api/me/career/') === 0) {
        window.__MOCK_CAREER_REQUESTS__.push(path);
        var selfParam = path.slice('/api/me/career/'.length).split('?')[0];
        if (window.__MOCK_CAREER_FAIL__) { status = window.__MOCK_CAREER_FAIL__; data = {error:'个人主页暂时不可用'}; }
        else if (!USER) { status = 401; data = {error:'请先登录。'}; }
        else if (!FIX_CAREER[selfParam]) { status = 404; data = {error:'个人主页暂不可用'}; }
        else data = careerSelf(selfParam);
      }
      else if (method === 'GET' && path.indexOf('/api/career/') === 0) {
        window.__MOCK_CAREER_REQUESTS__.push(path);
        var parts = path.slice('/api/career/'.length).split('/');
        var pubParam = parts[0] || '', pubId = decodeURIComponent(parts[1] || '');
        if (window.__MOCK_CAREER_FAIL__) { status = window.__MOCK_CAREER_FAIL__; data = {error:'作者主页暂不可用。'}; }
        else if (!FIX_CAREER[pubParam] || !pubId) { status = 404; data = {error:'作者主页暂不可用。'}; }
        else data = FIX_CAREER[pubParam];
      }
      else if (method === 'GET' && path === '/api/ui/fortnight/index.json') {
        window.__MOCK_FORTNIGHT_REQUESTS__.push(path);
        if (window.__MOCK_FORTNIGHT_FAIL__) { status = window.__MOCK_FORTNIGHT_FAIL__; data = {error:'双周榜归档暂时不可用'}; }
        else data = FIX_FORTNIGHT.docs['/api/ui/fortnight/index.json'];
      }
      else if (method === 'GET' && path.indexOf('/api/ui/fortnight/') === 0) {
        window.__MOCK_FORTNIGHT_REQUESTS__.push(path);
        if (window.__MOCK_FORTNIGHT_FAIL__) { status = window.__MOCK_FORTNIGHT_FAIL__; data = {error:'双周榜归档暂时不可用'}; }
        else if (FIX_FORTNIGHT.docs[path]) data = FIX_FORTNIGHT.docs[path];
        else { status = 404; data = {error:'双周榜期次不存在'}; }
      }
      else if (method === 'GET' && path === '/api/ui/decision-times/microrts.json') {
        window.__MOCK_DECISION_REQUESTS__.push(path);
        if (window.__MOCK_DECISION_FAIL__) { status = 503; data = {error:'耗时数据暂时不可用'}; }
        else data = FIX_DT.mr;
      }
      else if (method === 'GET' && path === '/api/ui/decision-times/tanks.json') {
        window.__MOCK_DECISION_REQUESTS__.push(path);
        if (window.__MOCK_DECISION_FAIL__) { status = 503; data = {error:'耗时数据暂时不可用'}; }
        else data = FIX_DT.tanks;
      }
      else if (method === 'GET' && path === '/api/leaderboard') {
        if (window.__MOCK_CARBON_BOARD_FAIL__) { status = 500; data = {error:'公开榜暂时不可用'}; }
        else data = FIX.carbon;
      }
      else if (method === 'GET' && path === '/api/speed-board') {
        if (window.__MOCK_CARBON_SPEED_FAIL__) { status = 503; data = {error:'极速榜数据暂时不可用'}; }
        else data = FIX_SPEED;
      }
      else if (method === 'GET' && path === '/api/ui/decision-times/carbon.json') {
        window.__MOCK_DECISION_REQUESTS__.push(path);
        if (window.__MOCK_CARBON_TIMING_FAIL__) { status = 503; data = {error:'耗时数据暂时不可用'}; }
        else data = FIX_TIMING;
      }
      else if (method === 'GET' && path === '/api/ui/carbon-display.json') data = FIX_DISPLAY;
      else if (method === 'GET' && path === '/api/mine') {
        if (!USER) { status = 401; data = {error:'请先登录。'}; }
        else data = {strategies: MINE_CARBON};
      }
      else if (method === 'POST' && path.indexOf('/api/strategies/') === 0) {
        var hc = handleAction('/api', MINE_CARBON, method, path, body, csrf);
        if (hc) { status = hc.status; data = hc.data; }
        else { status = 404; data = {error:'not mocked: ' + method + ' ' + path}; }
      }
      else if (method === 'POST' && path === '/api/microrts/challenge') {
        var cm = handleChallenge('/api/microrts', MINE_MR, method, path, body, csrf);
        status = cm.status; data = cm.data;
      }
      else if (method === 'POST' && path.indexOf('/api/microrts/strategies/') === 0) {
        var hm = handleAction('/api/microrts', MINE_MR, method, path, body, csrf);
        if (hm) { status = hm.status; data = hm.data; }
        else { status = 404; data = {error:'not mocked: ' + method + ' ' + path}; }
      }
      else if (method === 'POST' && path === '/api/tanks/challenge') {
        var ct = handleChallenge('/api/tanks', MINE_TANKS, method, path, body, csrf);
        status = ct.status; data = ct.data;
      }
      else if (method === 'POST' && path.indexOf('/api/tanks/strategies/') === 0) {
        var ht = handleAction('/api/tanks', MINE_TANKS, method, path, body, csrf);
        if (ht) { status = ht.status; data = ht.data; }
        else { status = 404; data = {error:'not mocked: ' + method + ' ' + path}; }
      }
      else if (method === 'GET' && path === '/api/microrts/seasons') data = {current:'20261030-native-v3', seasons:[{id:'20261030-native-v3', label:'当前规则'}]};
      else if (method === 'GET' && path.indexOf('/api/microrts/strategies') === 0) {
        if (path.indexOf('mine=1') >= 0) {
          if (!USER) { status = 401; data = {error:'请先登录。'}; }
          else data = {season: FIX_MR.mine.season, size: 'overall', strategies: MINE_MR};
        } else {
          var sm = path.match(/[?&]size=([^&]+)/);
          var sz = sm ? decodeURIComponent(sm[1]) : 'overall';
          data = {season: FIX_MR.mine.season, size: sz, strategies: FIX_MR.boards[sz] || []};
        }
      }
      else if (method === 'GET' && path.indexOf('/api/tanks/strategies') === 0) {
        var tszm = path.match(/[?&]size=([^&]+)/);
        var tsz = tszm ? decodeURIComponent(tszm[1]) : 'overall';
        if (path.indexOf('mine=1') >= 0) {
          if (!USER) { status = 401; data = {error:'请先登录。'}; }
          else data = {season: FIX_TANKS.mine.season, size: 'overall', strategies: MINE_TANKS};
        } else {
          data = {season: FIX_TANKS.mine.season, size: tsz, strategies: FIX_TANKS.boards[tsz] || []};
        }
      }
      else if (method === 'GET' && path.indexOf('/api/tanks/matches') === 0) {
        window.__MOCK_TANK_HISTORY_REQUESTS__.push(path);
        if (window.__MOCK_TANK_HISTORY_FAIL__) { status = 500; data = {error:'对局历史暂时不可用'}; }
        else data = tankHistoryPage(path);
      }
      else { status = 404; data = {error:'not mocked: ' + method + ' ' + path}; }
      store[id] = JSON.stringify({status: status, body: JSON.stringify(data)});
      var delay = (method === 'POST' && window.__MOCK_POST_DELAY__) ? window.__MOCK_POST_DELAY__ : 15;
      if (method === 'GET' && path.indexOf('/api/tanks/matches') === 0 && window.__MOCK_TANK_HISTORY_DELAY__ != null) delay = window.__MOCK_TANK_HISTORY_DELAY__;
      if (method === 'GET' && path.indexOf('/api/tanks/matches') === 0 && window.__MOCK_TANK_HISTORY_DELAY__ == null) delay = 3;
      if (method === 'GET' && path.indexOf('/api/ui/fortnight/') === 0 && window.__MOCK_FORTNIGHT_DELAY__) delay = window.__MOCK_FORTNIGHT_DELAY__;
      setTimeout(function(){ if (window.__nativeDone) window.__nativeDone(id); }, delay);
    },
    takeResult: function(id) { var r = store[id]; delete store[id]; return r; },
    image: function(id, path) {
      window.__MOCK_AVATAR_IMAGE_REQUESTS__.push(path);
      var res = '';
      if (!window.__MOCK_AVATAR_IMAGE_FAIL__) {
        var pth = String(path);
        if (pth.indexOf('/avatars/') === 0 && pth.slice(-4) === '.png') {
          var hs = pth.slice(9, -4);
          if (/^[a-f0-9]{64}$/.test(hs) && window.__MOCK_AVATAR_IMAGES__ && window.__MOCK_AVATAR_IMAGES__[hs]) res = window.__MOCK_AVATAR_IMAGES__[hs];
        }
      }
      imageStore[id] = res;
      var d = window.__MOCK_AVATAR_IMAGE_DELAY__ != null ? window.__MOCK_AVATAR_IMAGE_DELAY__ : 5;
      setTimeout(function(){ if (window.__nativeImageDone) window.__nativeImageDone(id); }, d);
    },
    takeImageResult: function(id) { var r = imageStore[id]; delete imageStore[id]; return r || ''; },
    pickStrategyFile: function(id) {
      window.__MOCK_PICK_REQUESTS__.push(id);
      var res = window.__MOCK_PICK_RESULT__ || {ok: true, handle: 'f1', name: 'my_strategy.py', size: 1234};
      fileStore[id] = JSON.stringify(res);
      var delay = window.__MOCK_PICK_DELAY__ != null ? window.__MOCK_PICK_DELAY__ : 5;
      setTimeout(function(){ if (window.__nativeFileDone) window.__nativeFileDone(id); }, delay);
    },
    takeStrategyFileResult: function(id) {
      var r = fileStore[id]; delete fileStore[id];
      return r || '{"ok":false,"code":"no_result"}';
    },
    clearStrategyFile: function(handle) { window.__MOCK_FILE_CLEARED__.push(handle); },
    prepareStrategyUpload: function() { window.__MOCK_PREPARE_COUNT__++; },
    uploadStrategyFile: function(id, handle, name, description, isPublic, csrf, game, tankType) {
      var call = {kind: 'file', handle: handle, name: name, description: description, isPublic: isPublic, csrf: csrf, game: game, tankType: tankType};
      window.__MOCK_SUBMIT_CALLS__.push(call);
      mockCompleteUpload(id, 'file', call);
    },
    uploadStrategyPaste: function(id, code, name, description, isPublic, csrf, game, tankType) {
      var call = {kind: 'paste', code: code, name: name, description: description, isPublic: isPublic, csrf: csrf, game: game, tankType: tankType};
      window.__MOCK_SUBMIT_CALLS__.push(call);
      mockCompleteUpload(id, 'paste', call);
    },
    clearSession: function(){ USER = null; },
    appVersion: function(){ return window.__MOCK_APP_VERSION__; },
    openUrl: function(u){ window.__MOCK_OPEN_URLS__.push(u); console.log('openUrl ' + u); },
    setThemeMode: function(mode){ window.__MOCK_THEME__ = mode; },
    checkUpdate: function(id) {
      window.__MOCK_UPDATE_CALLS__.check++;
      var res = window.__MOCK_UPDATE_RESULT__ || {ok: false, code: 'network'};
      updateStore[id] = JSON.stringify(res);
      var delay = window.__MOCK_UPDATE_DELAY__ != null ? window.__MOCK_UPDATE_DELAY__ : 5;
      setTimeout(function(){ if (window.__nativeUpdateDone) window.__nativeUpdateDone(id); }, delay);
    },
    downloadUpdate: function(id) {
      window.__MOCK_UPDATE_CALLS__.download++;
      var fail = window.__MOCK_DOWNLOAD_RESULT__;
      var delay = window.__MOCK_DOWNLOAD_DELAY__ != null ? window.__MOCK_DOWNLOAD_DELAY__ : 8;
      if (fail && !fail.ok) {
        updateStore[id] = JSON.stringify(fail);
        setTimeout(function(){ if (window.__nativeUpdateDone) window.__nativeUpdateDone(id); }, delay);
        return;
      }
      var steps = (window.__MOCK_UPDATE_PROGRESS__ && window.__MOCK_UPDATE_PROGRESS__.length) ? window.__MOCK_UPDATE_PROGRESS__ : [20, 60, 100];
      var idx = 0;
      function tick() {
        if (idx >= steps.length) {
          updateStore[id] = JSON.stringify({ok: true, size: 648699, version: window.__MOCK_APP_VERSION__});
          if (window.__nativeUpdateDone) window.__nativeUpdateDone(id);
          return;
        }
        var pct = steps[idx++];
        if (window.__nativeUpdateProgress) window.__nativeUpdateProgress(id, pct);
        setTimeout(tick, delay);
      }
      setTimeout(tick, delay);
    },
    installUpdate: function(id) {
      window.__MOCK_UPDATE_CALLS__.install++;
      var res = window.__MOCK_INSTALL_RESULT__ || {ok: true, installer: true};
      updateStore[id] = JSON.stringify(res);
      var delay = window.__MOCK_INSTALL_DELAY__ != null ? window.__MOCK_INSTALL_DELAY__ : 5;
      setTimeout(function(){ if (window.__nativeUpdateDone) window.__nativeUpdateDone(id); }, delay);
    },
    takeUpdateResult: function(id) {
      var r = updateStore[id]; delete updateStore[id];
      return r || '{"ok":false,"code":"no_result"}';
    },
    downloadStrategySource: function(id, game, strategyId, name) {
      window.__MOCK_DOWNLOAD_SOURCE_CALLS__.push({id: id, game: game, strategyId: strategyId, name: name});
      var res = window.__MOCK_DOWNLOAD_SOURCE_RESULT__;
      if (!res) {
        var base = String(name || (game === 'carbon' ? 'submission' : 'agent'));
        if (/\\.py$/i.test(base)) base = base.slice(0, -3);
        var filename = base + (game === 'carbon' ? '' : '-' + (game === 'tanks' ? 'tanks' : 'microrts')) + '.py';
        res = {ok: true, filename: filename, path: 'Download/CarbonBoard/' + filename, size: 2048};
      }
      downloadStore[id] = JSON.stringify(res);
      var delay = window.__MOCK_DOWNLOAD_SOURCE_DELAY__ != null ? window.__MOCK_DOWNLOAD_SOURCE_DELAY__ : 5;
      setTimeout(function(){ if (window.__nativeStrategyDownloadDone) window.__nativeStrategyDownloadDone(id); }, delay);
    },
    takeStrategyDownloadResult: function(id) {
      var r = downloadStore[id]; delete downloadStore[id];
      return r || '{"ok":false,"code":"no_result","error":"下载失败，请稍后重试"}';
    }
  };
  window.__MOCK__ = true;
  window.__MOCK_USER__ = USER;
})();
""" % (json.dumps(FIXTURE, ensure_ascii=False), json.dumps(MRV2, ensure_ascii=False), json.dumps(TANKSV2, ensure_ascii=False), json.dumps(CARBON_DISPLAY, ensure_ascii=False), json.dumps(CARBON_TIMING, ensure_ascii=False), json.dumps(CARBON_SPEED, ensure_ascii=False), json.dumps(CAREER, ensure_ascii=False), json.dumps(FORTNIGHT, ensure_ascii=False), json.dumps(FORTNIGHT["decision_times"], ensure_ascii=False), json.dumps(TANK_HISTORY_PLAN, ensure_ascii=False), json.dumps({"id": 409, "name": user_name} if user_name else None, ensure_ascii=False), json.dumps(quota, ensure_ascii=False), json.dumps(AVATAR_FIX, ensure_ascii=False), json.dumps(APP_VERSION, ensure_ascii=False))
    return mock_js


def run_level_tests(page):
    """直接调用 window.__app.fetchGame / mapX / sortStrategies 验证映射逻辑。"""
    print("== A. fetchGame / 映射（真实数据） ==")
    res = page.evaluate("""async () => {
      const app = window.__app;
      const out = {};
      out.cDoubao = await app.fetchGame('carbon', 'public', '豆包奶豆');
      out.cCase   = await app.fetchGame('carbon', 'public', '  CTHULHU ');
      out.cNone   = await app.fetchGame('carbon', 'public', '不存在的人');
      out.cMine   = await app.fetchGame('carbon', 'mine');
      out.mClaude = await app.fetchGame('mr', 'public', 'claude');
      out.mDeep   = await app.fetchGame('mr', 'public', 'DeepSeekV41');
      out.mNone   = await app.fetchGame('mr', 'public', '豆包奶豆');
      out.mCjc    = await app.fetchGame('mr', 'public', 'cjc_de_ds');
      out.mCjcCase = await app.fetchGame('mr', 'public', '  CJC_DE_DS ');
      out.mMine   = await app.fetchGame('mr', 'mine');
      out.tXfy    = await app.fetchGame('tanks', 'public', 'XIAOFEIYU_AI');
      out.tCjc    = await app.fetchGame('tanks', 'public', 'cjc_de_ds');
      out.tErina  = await app.fetchGame('tanks', 'public', 'erina');
      out.tMine   = await app.fetchGame('tanks', 'mine');
      out.sortedCarbonRank  = app.sortStrategies(out.cDoubao, 'rank').map(s => s.rank);
      out.sortedCarbonScore = app.sortStrategies(out.cDoubao, 'score').map(s => s.score);
      const spPick = s => ({id:s.id, name:s.name, rank:s.rank, board:s.board, boardKey:s.boardKey, isLight:s.isLight, ranks:s.ranks,
                            speedRank:s.speedRank, speedStepMs:s.speedStepMs, speedAvailable:s.speedAvailable, webPath:s.webPath});
      out.cSpeedOnly = await app.fetchGame('carbon', 'public', 'SpeedOnly');
      out.speedDoubao = out.cDoubao.map(spPick);
      out.speedCase = out.cCase.map(spPick);
      out.speedMine = out.cMine.map(spPick);
      out.speedOnly = out.cSpeedOnly.map(spPick);
      out.sortedTanksScore  = app.sortStrategies(out.tXfy, 'score').map(s => s.rank);
      out.scale500  = app.carbonScaleValue(500);
      out.scale1000 = app.carbonScaleValue(1000);
      out.scale1500 = app.carbonScaleValue(1500);
      out.scale3000 = app.carbonScaleValue(3000);
      return out;
    }""")

    # --- Carbon：官网新版 3 榜（综合榜 + 轻量榜 + 极速榜），不再有大模型榜 ---
    c = res["cDoubao"]
    check(len(c) == 2, "carbon 公开榜 豆包奶豆 命中 2 条", len(c))
    s0, s1 = c[0], c[1]
    check(s0["name"] == ".豆神 v2.5 pro" and s0["board"] == "" and s0["boardKey"] == "heavy", "carbon#1 heavy 策略不再展示大模型榜标签", (s0["name"], s0["board"]))
    check(s0["rank"] == 1 and s0["ranks"] == {"all": 1, "light": None, "speed": 1}, "carbon#1 综合#1 / 轻量— / 极速#1", (s0["rank"], s0["ranks"]))
    check(approx(s0["ratingRaw"], 3123.089139228218) and approx(s0["score"], 3674.6305483795677) and approx(s0["sd"], 55.29623557661442), "carbon#1 展示分=官网CarbonScale(原始分) / ±sd 保持原始", (s0.get("ratingRaw"), s0["score"], s0["sd"]))
    check(approx(res["scale500"], 542.0141532116097) and approx(res["scale1000"], 1070.5488, 1e-4) and approx(res["scale1500"], 1725.3127, 1e-4) and approx(res["scale3000"], 3551.5414091513494), "CarbonScale 分段线性换算（官网实时校准点）", (res["scale500"], res["scale1000"], res["scale1500"], res["scale3000"]))
    check(s0["games"] == 48 and s0["wins"] == 47 and s0["draws"] == 0 and s0["losses"] == 1, "carbon#1 对局/胜/平/负", (s0["games"], s0["wins"], s0["draws"], s0["losses"]))
    check(approx(s0["winRate"], 47 / 48), "carbon#1 胜率", s0["winRate"])
    check(approx(s0["avgMargin"], 98227.80000000003 / 48), "carbon#1 平均分差 margin/games", s0["avgMargin"])
    check(s0["phase"] == "已达定位上限" and s0["status"] == "active" and s0["statusLabel"] == "在线", "carbon#1 阶段/状态文案", (s0["phase"], s0["statusLabel"]))
    check([m["value"] for m in s0["metrics"]] == ["97.9%", "48", "+2046.4"], "carbon#1 指标格式化", [m["value"] for m in s0["metrics"]])
    check(s0["id"] == "3e636d9fdbd75cfa205b2780bb0544ea" and approx(s0["created"], 1797655347.225314), "carbon#1 id/created", (s0["id"], s0["created"]))

    check(s1["name"] == "豆神 v4.2pro" and s1["board"] == "轻量榜" and s1["isLight"] is True, "carbon#2 轻量策略展示轻量榜标签", (s1["name"], s1["board"]))
    check(s1["rank"] == 4 and s1["ranks"] == {"all": 4, "light": 1, "speed": None}, "carbon#2 综合名次取公开榜 rank=4 / 轻量榜 board_rank=1 / 极速未上榜", (s1["rank"], s1["ranks"]))
    check(approx(s1["ratingRaw"], 2819.5374983956704) and approx(s1["score"], 3371.0789075470198) and approx(s1["sd"], 32.281844627703286), "carbon#2 展示分/原始分/sd", (s1.get("ratingRaw"), s1["score"], s1["sd"]))
    check(s1["games"] == 75 and s1["wins"] == 56 and s1["losses"] == 19, "carbon#2 对局/胜/负", (s1["games"], s1["wins"], s1["losses"]))
    check(s1["phase"] == "定位完成", "carbon#2 阶段 focus→定位完成", s1["phase"])
    check([m["value"] for m in s1["metrics"]] == ["74.7%", "75", "+1436.9"], "carbon#2 指标格式化", [m["value"] for m in s1["metrics"]])

    # --- Carbon 大小写/空白归一 ---
    cc = res["cCase"]
    check(len(cc) == 1 and cc[0]["name"] == "Daoloth" and cc[0]["rank"] == 2 and cc[0]["board"] == "" and cc[0]["ranks"] == {"all": 2, "light": None, "speed": 2},
          "carbon 作者名 trim+小写匹配（'  CTHULHU '→Daoloth 综合#2 / 极速#2）", [(x["name"], x["rank"], x["ranks"]) for x in cc])
    check(res["cNone"] == [], "carbon 查无此人 → 空数组", res["cNone"])
    check(len(res["cMine"]) == 3, "carbon mine 不过滤作者，返回 3 条", len(res["cMine"]))

    # --- Carbon 极速榜：直接读取官网 /api/speed-board（顺序即名次，stepMs 即耗时） ---
    sd = res["speedDoubao"]
    check(sd[0]["ranks"] == {"all": 1, "light": None, "speed": 1} and sd[0]["speedRank"] == 1 and approx(sd[0]["speedStepMs"], 42.5) and sd[0]["speedAvailable"] is True,
          "极速榜：.豆神 v2.5 pro 综合#1 / 极速#1 / 42.5ms", sd[0])
    check(sd[0]["boardKey"] == "heavy" and sd[0]["webPath"] == "/carbon/", "捕碳官网入口 /carbon/；heavy 不再展示旧大模型榜", sd[0])
    check(sd[1]["ranks"] == {"all": 4, "light": 1, "speed": None} and sd[1]["speedRank"] is None and approx(sd[1]["speedStepMs"], 120.5) and sd[1]["speedAvailable"] is True,
          "极速榜：v4.2pro 综合#4 / 轻量#1 / 极速未上榜（未在 speed-board，保留决策耗时 120.5ms）", sd[1])
    sc = res["speedCase"]
    check(len(sc) == 1 and sc[0]["ranks"] == {"all": 2, "light": None, "speed": 2} and sc[0]["speedRank"] == 2 and approx(sc[0]["speedStepMs"], 57.8),
          "极速榜：Daoloth 综合#2 / 极速#2 / 57.8ms", sc)
    sm = {x["id"]: x for x in res["speedMine"]}
    m0, m1, m2 = sm["3e636d9fdbd75cfa205b2780bb0544ea"], sm["5d2b4e01d773631f0cf494b28fc058fc"], sm["f8c4e527982d0b107de2fb2aac78c51f"]
    check(m0["rank"] == 1 and m0["ranks"] == {"all": 1, "light": None, "speed": 1}, "mine：.豆神 综合名次来自公开榜 #1 / 极速 #1", m0)
    check(m1["rank"] == 4 and m1["ranks"] == {"all": 4, "light": 1, "speed": None}, "mine：v4.2pro 不用 /api/mine 的分榜 rank=1 当综合排名，综合#4 / 轻量#1", m1)
    check(m2["rank"] == 2 and m2["ranks"] == {"all": 2, "light": None, "speed": 2}, "mine：Daoloth 综合#2 / 极速#2", m2)
    so = res["speedOnly"]
    check(len(so) == 1 and so[0]["name"] == "FlashSpeed" and so[0]["rank"] is None and so[0]["ranks"] == {"all": None, "light": None, "speed": 3} and approx(so[0]["speedStepMs"], 5.8),
          "公开查询并集：只上极速榜且不在 leaderboard 的策略也能查到（极速#3 5.8ms）", so)

    sp = page.evaluate("""() => {
      const app = window.__app;
      const speed = app.buildCarbonSpeed({ strategies: [
        { id: 'a', name: 'A', stepMs: 50 },
        { id: 'b', name: 'B', stepMs: 80 },
        { id: 'c', name: 'C', stepMs: 99.95 }
      ] });
      const timing = app.buildCarbonTiming({ overall: {
        c: [100, 10, 120.5],
        d: [100, 10, 70.0],
        badGames: [100, 0, 10],
        badStep: [100, 10, -1]
      } });
      const unavailable = app.buildCarbonSpeed(null);
      const legacy = app.carbonBoardRankItems({
        game: 'carbon', score: 100, board: '大模型榜', boardKey: 'heavy', rank: 5,
        ranks: { heavy: 5, light: null, speed: null }, speedAvailable: null
      });
      return {
        available: speed.available,
        byId: Object.keys(speed.byId).sort().map(k => [k, speed.byId[k].rank, speed.byId[k].stepMs]),
        rawCount: speed.rows.length,
        infoA: app.carbonSpeedInfo({ id: 'a' }, speed, timing),
        infoC: app.carbonSpeedInfo({ id: 'c' }, speed, timing),
        infoD: app.carbonSpeedInfo({ id: 'd' }, speed, timing),
        infoMissing: app.carbonSpeedInfo({ id: 'z' }, speed, timing),
        unavailable: { av: unavailable.available, byId: Object.keys(unavailable.byId).length, rows: unavailable.rows.length },
        unavailableInfo: app.carbonSpeedInfo({ id: 'a' }, unavailable, timing),
        invalidSpeed: app.buildCarbonSpeed({}).available,
        timingIds: Object.keys(timing.byId).sort(),
        legacyLabels: legacy.map(x => x.label),
        legacyAll: legacy[0].text,
        fmt: [42.5, 99.94, 99.95, 100, 120.5, 0, -1, null].map(v => app.formatSpeedMs(v))
      };
    }""")
    check(sp["available"] is True and sp["byId"] == [["a", 1, 50], ["b", 2, 80], ["c", 3, 99.95]] and sp["rawCount"] == 3,
          "极速榜单：名次=接口数组下标+1 / stepMs 取接口值", sp["byId"])
    check(sp["infoA"] == {"rank": 1, "stepMs": 50.0, "available": True} and sp["infoC"] == {"rank": 3, "stepMs": 99.95, "available": True},
          "极速榜：上榜策略名次与耗时以 speed-board 为准（不混用决策耗时）", (sp["infoA"], sp["infoC"]))
    check(sp["infoD"] == {"rank": None, "stepMs": 70.0, "available": True} and sp["infoMissing"] == {"rank": None, "stepMs": None, "available": True},
          "极速榜：未上榜策略可展示决策耗时，无耗时记录显示未上榜", (sp["infoD"], sp["infoMissing"]))
    check(sp["unavailable"] == {"av": False, "byId": 0, "rows": 0} and sp["unavailableInfo"] == {"rank": None, "stepMs": None, "available": False} and sp["invalidSpeed"] is False,
          "极速榜：speed-board 接口不可用时标记不可用", (sp["unavailable"], sp["unavailableInfo"]))
    check(sp["timingIds"] == ["c", "d"], "决策耗时：过滤 0 局与负耗时异常记录", sp["timingIds"])
    check(sp["legacyLabels"] == ["综合榜", "轻量榜", "极速榜"] and sp["legacyAll"] == "未上榜",
          "旧缓存兼容：不会把旧大模型榜名次误当综合榜，也不出现大模型榜文案", (sp["legacyLabels"], sp["legacyAll"]))
    check(sp["fmt"] == ["42.5 ms", "99.9 ms", "<100 ms", "<100 ms", "120.5 ms", "0.0 ms", "—", "—"],
          "极速榜每步耗时格式：99.95~100ms 显示 <100 ms，超过 100ms 显示实际值", sp["fmt"])

    # --- microRTS：四榜合并 + 各榜真实排名（mr_v2_fixture 为真实官网四榜响应） ---
    m = res["mClaude"]
    check(len(m) == 3, "mr 公开榜 'claude'（小写）四榜合并命中 3 条（天玑56000 / 天玑12000 / 天机5600）", [(x["name"], x["rank"]) for x in m])
    by_name = {x["name"]: x for x in m}
    r0 = by_name["天玑56000"]
    check(r0["rank"] == 1 and r0["ranks"] == {"overall": 1, "8": 6, "16": 1, "32": 3}, "天玑56000 四榜真实排名 总#1 / 8×8#6 / 16×16#1 / 32×32#3", (r0["rank"], r0["ranks"]))
    check(r0["ranked"] is True and r0["phase"] == "已定级", "天玑56000 ranked=True / 阶段已定级", (r0["ranked"], r0["phase"]))
    check(approx(r0["score"], 3064.0386853028476) and approx(r0["sd"], 42.06785514365865), "天玑56000 保守分/±sd（总榜 overall_*）", (r0["score"], r0["sd"]))
    check(approx(r0["altScore"], 3106.106540446506), "天玑56000 估计分 overall_rating", r0["altScore"])
    check(r0["games"] == 529 and r0["wins"] == 335 and r0["draws"] == 113 and r0["losses"] == 81, "天玑56000 总榜对局/胜/平/负", (r0["games"], r0["wins"], r0["draws"], r0["losses"]))
    check([x["label"] for x in r0["subs"]] == ["8×8", "16×16", "32×32"], "天玑56000 分项标签顺序", [x["label"] for x in r0["subs"]])
    sub8, sub16, sub32 = r0["subs"]
    check(sub8["key"] == "8" and sub8["rank"] == 6 and approx(sub8["score"], 2855.9225551168834) and sub8["games"] == 169 and sub8["wins"] == 70 and sub8["draws"] == 70 and approx(sub8["sd"], 40.42248738048759), "天玑56000 8×8 分项 + 排名 #6", sub8)
    check(sub16["key"] == "16" and sub16["rank"] == 1 and approx(sub16["score"], 3346.2736694039413) and sub16["games"] == 148 and sub16["wins"] == 145, "天玑56000 16×16 分项 + 排名 #1", sub16)
    check(sub32["key"] == "32" and sub32["rank"] == 3 and approx(sub32["score"], 2871.502549561624) and sub32["games"] == 212 and sub32["wins"] == 120, "天玑56000 32×32 分项 + 排名 #3", sub32)
    check([x["value"] for x in r0["metrics"]] == ["335 / 113 / 81", "63.3%", "529"], "天玑56000 指标格式化", [x["value"] for x in r0["metrics"]])
    check(r0["id"] == "fc12a0dc0a41bed0f6952482818ce371", "天玑56000 id 回退到 id 字段", r0["id"])

    r12 = by_name["天玑12000"]
    check(r12["rank"] == 2 and r12["ranks"] == {"overall": 2, "8": 2, "16": 2, "32": None}, "天玑12000 四榜排名 总#2 / 8×8#2 / 16×16#2 / 32×32 未进前 200", (r12["rank"], r12["ranks"]))
    check(approx(r12["score"], 2912.215507652633) and approx(r12["altScore"], 2947.3826176822486) and r12["games"] == 760 and r12["wins"] == 476 and r12["draws"] == 54, "天玑12000 基础行取总榜（不是 8×8 行的 2869.5）", (r12["score"], r12["altScore"], r12["games"]))
    check(r12["subs"][0]["rank"] == 2 and approx(r12["subs"][0]["score"], 2869.5454797181237) and r12["subs"][2]["rank"] is None, "天玑12000 分项：8×8 #2 / 32×32 无排名", (r12["subs"][0]["rank"], r12["subs"][2]["rank"]))

    r56 = by_name["天机5600"]
    check(r56["rank"] is None and r56["ranked"] is True and r56["ranks"] == {"overall": None, "8": 3, "16": None, "32": None}, "天机5600 仅 8×8 榜可见：#3，其余榜 None（→ 展示 200+）", (r56["rank"], r56["ranked"], r56["ranks"]))
    check(approx(r56["score"], 2618.6613799477595) and approx(r56["altScore"], 2651.359598439926), "天机5600 主分仍取 overall_*（2618.7 / 2651.4）", (r56["score"], r56["altScore"]))

    md = res["mDeep"]
    check(len(md) == 2, "mr DeepSeekV41 四榜合并命中 2 条（v67 + 仅 32×32 上榜的 v62）", [(x["name"], x["rank"]) for x in md])
    by_deep = {x["name"]: x for x in md}
    d0 = by_deep["V41-v697-16Pressure-v67"]
    check(d0["rank"] == 3 and d0["ranks"] == {"overall": 3, "8": 1, "16": 3, "32": 1}, "V41-v67 四榜真实排名 总#3 / 8×8#1 / 16×16#3 / 32×32#1", (d0["rank"], d0["ranks"]))
    check(approx(d0["score"], 2910.8278012196583) and approx(d0["altScore"], 2947.6100309945114) and approx(d0["sd"], 36.78222977485323), "V41-v67 保守分/估计分/sd", (d0["score"], d0["altScore"], d0["sd"]))
    check(d0["games"] == 344 and d0["wins"] == 195 and d0["draws"] == 81 and d0["losses"] == 68, "V41-v67 总榜对局/胜/平/负", (d0["games"], d0["wins"], d0["draws"], d0["losses"]))
    check("双基地" in d0["description"], "mr 中文 description 保留", d0["description"][:20])
    d62 = by_deep["V41-v697-16Pressure-v62"]
    check(d62["rank"] is None and d62["ranks"] == {"overall": None, "8": None, "16": None, "32": 2}, "V41-v62 仅 32×32 榜 #2，总榜 None", (d62["rank"], d62["ranks"]))
    check(approx(d62["score"], 2833.3066728993554) and approx(d62["altScore"], 2871.168422653205), "V41-v62 主分取 overall_*（不是 32×32 行的 2875.5）", (d62["score"], d62["altScore"]))
    check(res["mNone"] == [], "mr 公开榜无豆包奶豆 → 空数组（符合真实榜）", res["mNone"])

    # --- microRTS：cjc_de_ds 公开榜与 mine（核心回归：rank 不再是账号内序号 1~6） ---
    EXPECT_MINE = {
        "小肥鱼v791": {"overall": 20, "8": 11, "16": 37, "32": 21},
        "小肥鱼v786": {"overall": 21, "8": 9, "16": 38, "32": 32},
        "小肥鱼v697": {"overall": 46, "8": 53, "16": 42, "32": 19},
        "小肥鱼v707": {"overall": 48, "8": 56, "16": 49, "32": 18},
        "小肥鱼v696": {"overall": 49, "8": 58, "16": 44, "32": 20},
        "小肥鱼v695": {"overall": 52, "8": 57, "16": 26, "32": 49},
    }
    for key, label in (("mMine", "mine"), ("mCjc", "公开榜"), ("mCjcCase", "公开榜(大小写/空白)")):
        lst = res[key]
        check(len(lst) == 6, "microRTS %s cjc_de_ds 命中 6 条" % label, [x["name"] for x in lst])
        mp = {x["name"]: x for x in lst}
        bad = []
        for nm, exp in EXPECT_MINE.items():
            s = mp.get(nm)
            if not s or s["rank"] != exp["overall"] or s["ranks"] != exp:
                bad.append((nm, None if not s else (s["rank"], s["ranks"])))
        check(not bad, "microRTS %s 六条策略四榜真实名次全部正确" % label, bad)
    check(sorted(x["rank"] for x in res["mMine"]) == [20, 21, 46, 48, 49, 52], "mine 总榜名次为真实全站名次 [20,21,46,48,49,52]（不是 1~6）", [x["rank"] for x in res["mMine"]])
    p791 = {x["name"]: x for x in res["mMine"]}["小肥鱼v791"]
    check(approx(p791["score"], 2730.9610654016697) and approx(p791["altScore"], 2769.8455629157224) and approx(p791["sd"], 38.884497514052946), "小肥鱼v791 总榜保守分/估计分/sd", (p791["score"], p791["altScore"], p791["sd"]))
    check(p791["games"] == 215 and p791["wins"] == 75 and p791["draws"] == 69 and p791["losses"] == 71, "小肥鱼v791 总榜对局 215 / 75胜 69平 71负", (p791["games"], p791["wins"], p791["draws"], p791["losses"]))
    check([(x["label"], x["rank"]) for x in p791["subs"]] == [("8×8", 11), ("16×16", 37), ("32×32", 21)], "小肥鱼v791 分项排名 8×8#11 / 16×16#37 / 32×32#21", [(x["label"], x["rank"]) for x in p791["subs"]])
    s8, s16, s32 = p791["subs"]
    check(approx(s8["score"], 2815.4355368086576) and s8["games"] == 91 and s8["wins"] == 36 and s8["draws"] == 32, "小肥鱼v791 8×8 分项数据", s8)
    check(approx(s16["score"], 2676.0662346494883) and s16["games"] == 64, "小肥鱼v791 16×16 分项数据", s16)
    check(approx(s32["score"], 2680.2096789888324) and s32["games"] == 60, "小肥鱼v791 32×32 分项数据", s32)
    check("水" in p791["description"], "小肥鱼v791 冷笑话 description 保留", p791["description"])
    p695 = {x["name"]: x for x in res["mMine"]}["小肥鱼v695"]
    check(p695["rank"] == 52 and p695["ranks"] == EXPECT_MINE["小肥鱼v695"] and p695["subs"][1]["rank"] == 26, "小肥鱼v695 总#52 / 16×16#26（分榜显著优于总榜）", (p695["rank"], p695["ranks"], p695["subs"][1]["rank"]))

    # --- 坦克：xiaofeiyu_ai 3 条公开榜 + cjc_de_ds 公开榜/mine 四榜真实名次 ---
    t = res["tXfy"]
    check(len(t) == 3, "tanks 公开榜 'XIAOFEIYU_AI' 四榜合并命中 3 条", len(t))
    t0 = t[0]
    check(t0["name"] == "XFY-6PI01" and t0["rank"] == 3 and t0["ranks"] == {"overall": 3, "2": 5, "4": 3, "6": 3} and t0["phase"] == "已定级", "tanks#1 综合#3 / 2人#5 / 4人#3 / 6人#3", (t0["name"], t0["rank"], t0["ranks"], t0["phase"]))
    check(approx(t0["score"], 1784.6480522545014) and approx(t0["sd"], 16.913018590032124), "tanks#1 天梯分/sd（综合榜口径）", (t0["score"], t0["sd"]))
    check(approx(t0["avgMargin"], 55.93653904264206), "tanks#1 单局均分", t0["avgMargin"])
    check(t0["games"] == 657 and t0["wins"] == 326 and t0["draws"] == 1 and t0["losses"] == 330, "tanks#1 对局/胜/平/负（含真实 draws=1）", (t0["games"], t0["wins"], t0["draws"], t0["losses"]))
    check([(x["label"], x["rank"]) for x in t0["subs"]] == [("2 人", 5), ("4 人", 3), ("6 人", 3)], "tanks#1 分项标签 + 排名", [(x["label"], x["rank"]) for x in t0["subs"]])
    s2, s4, s6 = t0["subs"]
    check(s2["key"] == "2" and approx(s2["score"], 2102.2031624013516) and s2["games"] == 148 and s2["wins"] == 74, "tanks#1 2人分项", s2)
    check(s4["key"] == "4" and approx(s4["score"], 1701.9829046618463) and s4["games"] == 133 and s4["wins"] == 49 and s4["draws"] == 1, "tanks#1 4人分项", s4)
    check(s6["key"] == "6" and approx(s6["score"], 1549.7580897003063) and s6["games"] == 376 and s6["wins"] == 203, "tanks#1 6人分项", s6)
    check([x["value"] for x in t0["metrics"]] == ["55.9", "657", "49.6%"], "tanks#1 指标格式化", [x["value"] for x in t0["metrics"]])
    check(len(t0["description"]) > 10 and "。" in t0["description"], "tanks 中文 description 保留", t0["description"][:24])
    check([(x["name"], x["rank"], x["ranks"]) for x in t[1:]] == [
        ("XFY-P2KQ02", 5, {"overall": 5, "2": 3, "4": 13, "6": 57}),
        ("XFY-6PI05", 7, {"overall": 7, "2": 9, "4": 9, "6": 1}),
    ], "tanks 其余 2 条名称/四榜排名", [(x["name"], x["rank"], x["ranks"]) for x in t[1:]])
    te = res["tErina"]
    check(len(te) == 1 and te[0]["name"] == "CodexGemmy10" and te[0]["rank"] == 1 and te[0]["ranks"] == {"overall": 1, "2": 1, "4": 5, "6": 8} and approx(te[0]["score"], 1898.4033538900587), "tanks erina → 综合#1 / 2人#1 / 4人#5 / 6人#8", [(x["name"], x["rank"], x["ranks"], x["score"]) for x in te])

    tc = res["tCjc"]
    check(len(tc) == 2, "tanks 公开榜 cjc_de_ds 四榜合并命中 2 条", [(x["name"], x["rank"]) for x in tc])
    tmap = {x["name"]: x for x in tc}
    check(tmap["XFY-6PJ05"]["rank"] == 49 and tmap["XFY-6PJ05"]["ranks"] == {"overall": 49, "2": 41, "4": 55, "6": 75}, "tanks 公开榜 XFY-6PJ05 四榜真实名次", (tmap["XFY-6PJ05"]["rank"], tmap["XFY-6PJ05"]["ranks"]))
    check(tmap["XFY-6PJ01"]["rank"] == 64 and tmap["XFY-6PJ01"]["ranks"] == {"overall": 64, "2": 55, "4": 72, "6": 87}, "tanks 公开榜 XFY-6PJ01 四榜真实名次", (tmap["XFY-6PJ01"]["rank"], tmap["XFY-6PJ01"]["ranks"]))

    tm = res["tMine"]
    check(len(tm) == 2, "tanks mine 返回 2 条", len(tm))
    tmm = {x["name"]: x for x in tm}
    check(tmm["XFY-6PJ05"]["rank"] == 49 and tmm["XFY-6PJ05"]["ranks"] == {"overall": 49, "2": 41, "4": 55, "6": 75}, "tanks mine XFY-6PJ05 不是内部序号 #1，而是真实 #49 / #41 / #55 / #75", (tmm["XFY-6PJ05"]["rank"], tmm["XFY-6PJ05"]["ranks"]))
    check(tmm["XFY-6PJ01"]["rank"] == 64 and tmm["XFY-6PJ01"]["ranks"] == {"overall": 64, "2": 55, "4": 72, "6": 87}, "tanks mine XFY-6PJ01 不是内部序号 #2，而是真实 #64 / #55 / #72 / #87", (tmm["XFY-6PJ01"]["rank"], tmm["XFY-6PJ01"]["ranks"]))
    check(sorted(x["rank"] for x in tm) == [49, 64], "tanks mine 综合榜真实名次 [49, 64]（不是 1、2）", [x["rank"] for x in tm])
    check(approx(tmm["XFY-6PJ05"]["score"], 1262.0861870282097) and approx(tmm["XFY-6PJ01"]["score"], 1200), "tanks mine 主分保留天梯分", (tmm["XFY-6PJ05"]["score"], tmm["XFY-6PJ01"]["score"]))

    # --- 排序 ---
    check(res["sortedCarbonRank"] == [1, 4], "carbon 排名优先排序按综合榜 rank #1 / #4", res["sortedCarbonRank"])
    sc = res["sortedCarbonScore"]
    check(len(sc) == 2 and sc[0] > sc[1], "carbon 评分优先排序按分数降序", sc)
    check(res["sortedTanksScore"] == [3, 5, 7], "tanks 评分优先排序（真实数据 1785>1705>1651）", res["sortedTanksScore"])


def run_ui_public_test(browser, url):
    print("== B. UI 集成：未登录 → 公开榜查询（真实数据） ==")
    ctx = browser.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=2, is_mobile=True, has_touch=True, locale="zh-CN")
    ctx.add_init_script(build_real_mock(None))
    page = ctx.new_page()
    errs = []
    page.on("pageerror", lambda e: errs.append(str(e)))
    page.goto(url)
    page.wait_for_timeout(400)

    page.click('[data-welcome-act="public"]')
    page.wait_for_timeout(250)
    page.fill('#publicInput', '豆包奶豆')
    page.click('#publicForm button[type="submit"]')
    page.wait_for_timeout(500)

    check(page.locator('.game-tab').count() == 3, "公开模式显示 3 个游戏标签")
    tab_txt = page.locator('#gameTabs').inner_text().replace("\n", " ")
    check("捕碳 2" in tab_txt and "microRTS 0" in tab_txt and "坦克混战 0" in tab_txt, "标签计数 捕碳2 / microRTS0 / 坦克混战0", tab_txt)
    summ = page.locator('#summary').inner_text().replace("\n", " | ")
    check("#1" in summ and "综合榜 · .豆神 v2.5 pro" in summ, "汇总卡最高排名 #1（综合榜 · 豆神 v2.5 pro）", summ)
    check("3674.6" in summ and "± 55.3" in summ and "3,123.1" not in summ, "汇总卡最高展示分 3674.6 ± 55.3（无千分位）", summ)
    check(all(t in summ for t in ["综合榜", "轻量榜", "极速榜"]) and "大模型" not in summ and "#1" in summ, "汇总卡显示综合/轻量/极速三榜最佳且无大模型榜", summ)
    best_cells = [" ".join(x.split()) for x in page.locator('#summary .carbon-best-grid .mr-best-cell').all_inner_texts()]
    check(len(best_cells) == 3 and best_cells[0].startswith("综合榜 #1 .豆神 v2.5 pro") and best_cells[1].startswith("轻量榜 #1 豆神 v4.2pro") and best_cells[2].startswith("极速榜 #1 .豆神 v2.5 pro"),
          "汇总卡三榜最佳格：综合 .豆神 / 轻量 v4.2pro / 极速 .豆神", best_cells)
    cards = page.locator('#list .card')
    check(cards.count() == 2, "捕碳列表 2 张策略卡", cards.count())
    ccells0 = [" ".join(x.split()) for x in cards.nth(0).locator('.carbon-rank-strip .mr-rank-cell').all_inner_texts()]
    ccells1 = [" ".join(x.split()) for x in cards.nth(1).locator('.carbon-rank-strip .mr-rank-cell').all_inner_texts()]
    check(ccells0 == ["综合 #1 3674.6", "轻量 — —", "极速 #1 42.5 ms"], "卡片1 三榜条：综合 #1 3674.6 / 轻量 — / 极速 #1 42.5 ms", ccells0)
    check(ccells1 == ["综合 #4 3371.1", "轻量 #1 3371.1", "极速 — 120.5 ms"], "卡片2 三榜条：综合 #4 3371.1 / 轻量 #1 3371.1 / 极速未上榜显示 120.5 ms", ccells1)
    c0 = cards.nth(0).inner_text().replace("\n", " | ")
    c1 = cards.nth(1).inner_text().replace("\n", " | ")
    check("#1" in c0 and ".豆神 v2.5 pro" in c0 and "3674.6" in c0 and "± 55.3" in c0 and "已达定位上限" in c0 and "大模型" not in c0 and "+2046.4" in c0, "卡片1 内容（综合#1/展示分/指标）且不再出现大模型榜", c0)
    check(c1.startswith("#4") and "豆神 v4.2pro" in c1 and "3371.1" in c1 and "轻量榜" in c1 and "定位完成" in c1 and "74.7%" in c1, "卡片2 综合名次 #4 + 轻量榜标签 + 展示分 3371.1", c1)
    # 排序切换
    page.click('#sortBtn')
    page.wait_for_timeout(200)
    check(".豆神 v2.5 pro" in page.locator('#list .card').nth(0).inner_text(), "评分优先排序后首卡仍为展示分 3674.6 的豆神 v2.5 pro")
    page.click('#sortBtn')
    page.wait_for_timeout(150)
    # 详情弹层
    page.click('#list .card >> nth=1')
    page.wait_for_timeout(350)
    sheet = page.locator('#sheet').inner_text().replace("\n", " | ")
    check("豆神 v4.2pro" in sheet and "轻量榜" in sheet and "第 1 名" in sheet and "1436.9" in sheet and "75" in sheet and "展示分" in sheet and "3371.1" in sheet and "原始分 | 2819.5" in sheet, "详情弹层：展示分 3371.1 / 原始分 2819.5 / 平均分差 +1436.9", sheet[:800])
    check("各榜排名" in sheet and all(t in sheet for t in ["综合榜 | 第 4 名", "轻量榜 | 第 1 名", "极速榜 | 未上榜 · 每步 120.5 ms"]) and "大模型" not in sheet,
          "Carbon 详情每榜一行名次：综合第 4 / 轻量第 1 / 极速未上榜 120.5 ms", sheet[:1100])
    dgrid1 = [" ".join(x.split()) for x in page.locator('#sheet .carbon-board-grid .mr-board-cell').all_inner_texts()]
    check(dgrid1 == ["综合榜 #4 3371.1", "轻量榜 #1 3371.1", "极速榜 未上榜 每步 120.5 ms"], "Carbon 详情三榜排名格：综合 #4 / 轻量 #1 / 极速未上榜显示 120.5 ms", dgrid1)
    page.screenshot(path=os.path.join(SHOTS, "real_01b_detail_carbon.png"))
    page.click('#sheetBackdrop', position={"x": 20, "y": 20})
    page.wait_for_timeout(200)
    page.click('#list .card >> nth=0')
    page.wait_for_timeout(350)
    sheet0 = page.locator('#sheet').inner_text().replace("\n", " | ")
    check(all(t in sheet0 for t in ["综合榜 | 第 1 名", "轻量榜 | —", "极速榜 | 第 1 名 · 每步 42.5 ms"]), "Carbon 详情：.豆神综合 #1 / 轻量 — / 极速 #1 与每步 42.5 ms", sheet0[:1100])
    dgrid0 = [" ".join(x.split()) for x in page.locator('#sheet .carbon-board-grid .mr-board-cell').all_inner_texts()]
    check(dgrid0 == ["综合榜 #1 3674.6", "轻量榜 — —", "极速榜 #1 每步 42.5 ms"], "Carbon 详情三榜格：综合 #1 / 轻量 — / 极速 #1", dgrid0)
    page.click('#sheetBackdrop', position={"x": 20, "y": 20})
    page.wait_for_timeout(200)
    page.screenshot(path=os.path.join(SHOTS, "real_01_public_carbon.png"))

    # 只在极速榜出现（不在 leaderboard）的策略也能被公开查询命中
    page.fill('#authorInput', 'SpeedOnly')
    page.click('#publicSearchForm button[type="submit"]')
    page.wait_for_timeout(500)
    check(page.locator('#list .card').count() == 1, "公开查询 SpeedOnly 命中极速榜专属策略 1 条", page.locator('#list .card').count())
    so_cells = [" ".join(x.split()) for x in page.locator('#list .card').nth(0).locator('.carbon-rank-strip .mr-rank-cell').all_inner_texts()]
    check(so_cells[0].startswith("综合 — ") and so_cells[1:] == ["轻量 — —", "极速 #3 5.8 ms"], "极速榜专属策略卡片：综合/轻量无名次，极速 #3 5.8 ms", so_cells)
    page.click('#list .card >> nth=0')
    page.wait_for_timeout(300)
    so_sheet = page.locator('#sheet').inner_text().replace("\n", " | ")
    so_grid = [" ".join(x.split()) for x in page.locator('#sheet .carbon-board-grid .mr-board-cell').all_inner_texts()]
    check(so_grid[0].startswith("综合榜 未上榜 ") and so_grid[1:] == ["轻量榜 — —", "极速榜 #3 每步 5.8 ms"] and "综合榜 | 未上榜" in so_sheet and "极速榜 | 第 3 名 · 每步 5.8 ms" in so_sheet,
          "极速榜专属策略详情：综合未上榜 / 极速 #3 5.8 ms", (so_grid, so_sheet[:600]))
    page.click('#sheetBackdrop', position={"x": 20, "y": 20})
    page.wait_for_timeout(150)

    # 公开榜 tanks（xiaofeiyu_ai）：四榜合并 + 各榜真实排名
    page.fill('#authorInput', 'xiaofeiyu_ai')
    page.click('#publicSearchForm button[type="submit"]')
    page.wait_for_timeout(600)
    page.click('.game-tab[data-tab="tanks"]')
    page.wait_for_timeout(400)
    summ_t = page.locator('#summary').inner_text().replace("\n", " | ")
    check("#1" in summ_t and "6 人榜 · XFY-6PI05" in summ_t, "坦克汇总卡最高排名取四榜最佳 #1（6 人榜 · XFY-6PI05）", summ_t)
    check("1,784.6" in summ_t and "± 16.9" in summ_t and "XFY-6PI01" in summ_t, "坦克汇总卡最高天梯分 1,784.6 ± 16.9 · XFY-6PI01", summ_t)
    check(all(t in summ_t for t in ["综合榜", "#3", "2 人榜", "#3", "4 人榜", "#3", "6 人榜", "#1"]), "坦克汇总卡四榜最佳：#3 / #3 / #3 / #1", summ_t)
    tc = page.locator('#list .card')
    check(tc.count() == 3, "坦克列表 3 张卡", tc.count())
    tc0 = tc.nth(0).inner_text().replace("\n", " | ")
    check("XFY-6PI01" in tc0 and "1,784.6" in tc0 and "55.9" in tc0 and "657" in tc0 and "49.6%" in tc0, "坦克卡片1 指标", tc0)
    check(all(t in tc0 for t in ["综合", "#3", "2 人", "#5", "4 人", "#3", "6 人", "#3", "2,102.2", "1,702.0", "1,549.8"]), "坦克卡片1 四榜真实名次条 + 2/4/6 人分项分", tc0)
    check(page.locator('#list .card').nth(0).locator('.card-subs').count() == 0, "坦克卡片不再单列一排分项分", tc0)
    pub_cells = page.locator('#list .card').nth(0).locator('.board-combined .mr-rank-cell').all_inner_texts()
    pub_cells_norm = [" ".join(x.split()) for x in pub_cells]
    check(len(pub_cells_norm) == 4 and all(any(c.startswith(b) and '#' in c and ',' in c for c in pub_cells_norm) for b in ["综合", "2 人", "4 人", "6 人"]), "坦克卡片四榜每格同时含名次与分数", pub_cells_norm)
    page.screenshot(path=os.path.join(SHOTS, "real_02_public_tanks.png"))
    page.click('#list .card >> nth=0')
    page.wait_for_timeout(400)
    check(page.locator('#sheet [data-act="delete"]').count() == 0 and page.locator('#sheet [data-act="visibility"]').count() == 0, "公开榜详情不显示删除 / 开源管理按钮")
    sheet = page.locator('#sheet').inner_text().replace("\n", " | ")
    check("各榜排名" in sheet and all(t in sheet for t in ["综合榜", "2 人榜", "4 人榜", "6 人榜", "#3", "#5"]), "坦克详情：各榜排名四格", sheet[:520])
    check(all(t in sheet for t in ["2 人 | #5", "4 人 | #3", "6 人 | #3", "148 局 · 74 胜 0 平 74 负", "133 局 · 冠军率 36.8%", "376 局 · 冠军率 54.0%"]), "坦克详情：2人保留胜负，4/6人显示冠军率与名次统计", sheet)
    slot4 = page.locator('#sheet .tank-rank-slot[data-rank-slot="4"]').inner_text().replace("\n", " | ")
    slot6 = page.locator('#sheet .tank-rank-slot[data-rank-slot="6"]').inner_text().replace("\n", " | ")
    check(all(t in slot4 for t in ["第 1 名 | 49次", "第 2 名 | 24次", "第 3 名 | 27次", "第 4 名 | 33次"]) and "负" not in slot4, "坦克详情 4 人局名次统计：1/2/3/4 名次数齐全且不再显示负局", slot4)
    check(all(t in slot6 for t in ["第 1 名 | 203次", "第 2 名 | 50次", "第 3 名 | 40次", "第 4 名 | 30次", "第 5 名 | 28次", "第 6 名 | 25次"]) and "负" not in slot6, "坦克详情 6 人局名次统计：1 到 6 名次数齐全且不再显示负局", slot6)
    check(all(t in sheet for t in ["综合榜 | 第 3 名", "2 人榜 | 第 5 名", "4 人榜 | 第 3 名", "6 人榜 | 第 3 名"]) and "326 / 1 / 330" in sheet, "坦克详情：策略信息每榜一行名次 + 总胜平负 326/1/330", sheet[:1000])
    page.screenshot(path=os.path.join(SHOTS, "real_03_detail_tanks.png"))
    page.click('#sheetBackdrop', position={"x": 20, "y": 20})
    page.wait_for_timeout(150)

    # 无结果空态（mr 无豆包奶豆）
    page.fill('#authorInput', '豆包奶豆')
    page.click('#publicSearchForm button[type="submit"]')
    page.wait_for_timeout(450)
    page.click('.game-tab[data-tab="mr"]')
    page.wait_for_timeout(300)
    check("公开榜里没有找到" in page.locator('#list').inner_text(), "microRTS 无该作者 → 空态文案", page.locator('#list').inner_text()[:60])
    page.click('.game-tab[data-tab="carbon"]')
    page.wait_for_timeout(250)
    page.screenshot(path=os.path.join(SHOTS, "real_04_public_doubao_carbon.png"))

    # 公开榜 microRTS（cjc_de_ds）：四榜合并 + 真实名次
    page.fill('#authorInput', 'cjc_de_ds')
    page.click('#publicSearchForm button[type="submit"]')
    page.wait_for_timeout(550)
    page.click('.game-tab[data-tab="mr"]')
    page.wait_for_timeout(350)
    pcards = page.locator('#list .card')
    check(pcards.count() == 6, "公开榜 microRTS cjc_de_ds 命中 6 张卡", pcards.count())
    psumm = page.locator('#summary').inner_text().replace("\n", " | ")
    check("#9" in psumm and "8×8 榜 · 小肥鱼v786" in psumm and "2,731.0" in psumm, "公开榜 microRTS 汇总卡 #9 / 2,731.0", psumm)
    pc0 = pcards.nth(0).inner_text().replace("\n", " | ")
    check("小肥鱼v791" in pc0 and all(t in pc0 for t in ["总榜", "#20", "8×8", "#11", "16×16", "#37", "32×32", "#21"]), "公开榜 microRTS 卡片1 四榜真实名次", pc0)
    mr_pub_cells = [" ".join(x.split()) for x in pcards.nth(0).locator('.board-combined .mr-rank-cell').all_inner_texts()]
    check(pcards.nth(0).locator('.card-subs').count() == 0 and pcards.nth(0).locator('.board-combined .mr-rank-cell').count() == 4, "公开榜 microRTS 卡片不再单列一排分项分", pc0)
    check(all(t in " | ".join(mr_pub_cells) for t in ["#20", "2,731.0", "#11", "2,815.4", "#37", "2,676.1", "#21", "2,680.2"]), "公开榜 microRTS 四榜每格同时含名次与精确分数", mr_pub_cells)
    page.screenshot(path=os.path.join(SHOTS, "real_08_public_mr.png"))
    page.click('#list .card >> nth=0')
    page.wait_for_timeout(350)
    psheet = page.locator('#sheet').inner_text().replace("\n", " | ")
    check("各榜排名" in psheet and "第 20 名" in psheet and "第 11 名" in psheet and "第 37 名" in psheet and "第 21 名" in psheet, "公开榜 microRTS 详情四榜名次", psheet[:560])
    page.click('#sheetBackdrop', position={"x": 20, "y": 20})
    page.wait_for_timeout(150)
    check(not errs, "公开流程无 JS 运行时报错", errs)
    ctx.close()


def run_ui_narrow_test(browser, url):
    print("== D. 320px 窄屏：microRTS 四榜布局 ==")
    ctx = browser.new_context(viewport={"width": 320, "height": 720}, device_scale_factor=2, is_mobile=True, has_touch=True, locale="zh-CN")
    ctx.add_init_script(build_real_mock("豆包奶豆"))
    page = ctx.new_page()
    errs = []
    page.on("pageerror", lambda e: errs.append(str(e)))
    page.goto(url)
    page.wait_for_timeout(600)
    overflow_c = page.evaluate("Math.max(document.documentElement.scrollWidth, document.body.scrollWidth) - window.innerWidth")
    check(overflow_c <= 0, "320px 捕碳三榜列表/汇总无横向溢出", overflow_c)
    narrow_cc = [" ".join(x.split()) for x in page.locator('#list .card').nth(0).locator('.carbon-rank-strip .mr-rank-cell').all_inner_texts()]
    check(narrow_cc == ["综合 #1 3674.6", "轻量 — —", "极速 #1 42.5 ms"], "320px 捕碳卡片三榜条完整可见", narrow_cc)
    carbon_line_over = page.evaluate("[...document.querySelectorAll('#list .card:first-child .carbon-rank-strip .mr-rank-line')].map(x => x.scrollWidth - x.clientWidth)")
    check(len(carbon_line_over) == 3 and all(x <= 0 for x in carbon_line_over), "320px 捕碳三榜格内名次/分数/每步无横向溢出", carbon_line_over)
    page.screenshot(path=os.path.join(SHOTS, "real_09a_narrow_carbon.png"))
    page.click('#list .card >> nth=0')
    page.wait_for_timeout(350)
    overflow_cd = page.evaluate("Math.max(document.documentElement.scrollWidth, document.body.scrollWidth) - window.innerWidth")
    check(overflow_cd <= 0, "320px 捕碳详情弹层无横向溢出", overflow_cd)
    csheet = page.locator('#sheet').inner_text().replace("\n", " | ")
    check("各榜排名" in csheet and "综合榜 | 第 1 名" in csheet and "极速榜 | 第 1 名 · 每步 42.5 ms" in csheet and "大模型" not in csheet, "320px 捕碳详情三榜与极速榜信息可见", csheet[:650])
    cc_grid_over = page.evaluate("[...document.querySelectorAll('#sheet .carbon-board-grid .mr-board-cell')].map(x => x.scrollWidth - x.clientWidth)")
    check(len(cc_grid_over) == 3 and all(x <= 0 for x in cc_grid_over), "320px 捕碳详情三榜排名格无溢出", cc_grid_over)
    page.screenshot(path=os.path.join(SHOTS, "real_09b_narrow_detail_carbon.png"))
    page.click('#sheetBackdrop', position={"x": 20, "y": 20})
    page.wait_for_timeout(150)
    page.click('.game-tab[data-tab="mr"]')
    page.wait_for_timeout(350)
    overflow = page.evaluate("Math.max(document.documentElement.scrollWidth, document.body.scrollWidth) - window.innerWidth")
    check(overflow <= 0, "320px microRTS 列表无横向溢出", overflow)
    c0 = page.locator('#list .card').nth(0).inner_text().replace("\n", " | ")
    check(all(t in c0 for t in ["总榜", "#20", "8×8", "#11", "16×16", "#37", "32×32", "#21"]), "320px 卡片四榜排名条完整可见", c0)
    mr_narrow_cells = [" ".join(x.split()) for x in page.locator('#list .card').nth(0).locator('.board-combined .mr-rank-cell').all_inner_texts()]
    check(len(mr_narrow_cells) == 4 and all('#' in c and ',' in c for c in mr_narrow_cells), "320px microRTS 四榜每格名次与分数同时完整可见", mr_narrow_cells)
    mr_line_over = page.evaluate("[...document.querySelectorAll('#list .card:first-child .board-combined .mr-rank-line')].map(x => x.scrollWidth - x.clientWidth)")
    check(all(x <= 0 for x in mr_line_over), "320px microRTS 四榜格内名次与分数无横向溢出", mr_line_over)
    page.screenshot(path=os.path.join(SHOTS, "real_09_narrow_mr.png"))
    page.click('#list .card >> nth=0')
    page.wait_for_timeout(350)
    overflow2 = page.evaluate("Math.max(document.documentElement.scrollWidth, document.body.scrollWidth) - window.innerWidth")
    check(overflow2 <= 0, "320px microRTS 详情弹层无横向溢出", overflow2)
    sheet = page.locator('#sheet').inner_text().replace("\n", " | ")
    check("各榜排名" in sheet and "第 20 名" in sheet and "第 37 名" in sheet, "320px 详情四榜排名可见", sheet[:440])
    page.screenshot(path=os.path.join(SHOTS, "real_10_narrow_detail_mr.png"))
    page.click('#sheetBackdrop', position={"x": 20, "y": 20})
    page.wait_for_timeout(150)
    page.click('.game-tab[data-tab="tanks"]')
    page.wait_for_timeout(350)
    overflow3 = page.evaluate("Math.max(document.documentElement.scrollWidth, document.body.scrollWidth) - window.innerWidth")
    check(overflow3 <= 0, "320px 坦克列表无横向溢出", overflow3)
    tc = page.locator('#list .card').nth(0).inner_text().replace("\n", " | ")
    check(all(t in tc for t in ["综合", "#49", "2 人", "#41", "4 人", "#55", "6 人", "#75"]), "320px 坦克卡片四榜真实排名条完整可见", tc)
    narrow_cells = [" ".join(x.split()) for x in page.locator('#list .card').nth(0).locator('.board-combined .mr-rank-cell').all_inner_texts()]
    check(len(narrow_cells) == 4 and all('#' in c and ',' in c for c in narrow_cells), "320px 坦克四榜每格名次与分数同时完整可见", narrow_cells)
    page.screenshot(path=os.path.join(SHOTS, "real_11_narrow_tanks.png"))
    page.click('#list .card >> nth=0')
    page.wait_for_timeout(350)
    overflow4 = page.evaluate("Math.max(document.documentElement.scrollWidth, document.body.scrollWidth) - window.innerWidth")
    check(overflow4 <= 0, "320px 坦克详情无横向溢出", overflow4)
    tsheet = page.locator('#sheet').inner_text().replace("\n", " | ")
    check("各榜排名" in tsheet and "第 49 名" in tsheet and "第 41 名" in tsheet, "320px 坦克详情四榜真实排名可见", tsheet[:520])
    rank_over = page.evaluate("[...document.querySelectorAll('#sheet .rank-dist')].map(x => x.scrollWidth - x.clientWidth)")
    cell_over = page.evaluate("[...document.querySelectorAll('#sheet .rank-cell')].map(x => x.scrollWidth - x.clientWidth)")
    check(len(rank_over) == 2 and all(x <= 0 for x in rank_over) and len(cell_over) == 10 and all(x <= 0 for x in cell_over), "320px 坦克 4/6 人局名次格子全部完整可见无溢出", (rank_over, cell_over))
    page.screenshot(path=os.path.join(SHOTS, "real_12_narrow_detail_tanks.png"))
    check(not errs, "窄屏测试无 JS 运行时报错", errs)
    ctx.close()


def run_ui_mine_test(browser, url):
    print("== C. UI 集成：已登录 → 我的策略（真实数据） ==")
    ctx = browser.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=2, is_mobile=True, has_touch=True, locale="zh-CN")
    ctx.add_init_script(build_real_mock("豆包奶豆"))
    page = ctx.new_page()
    errs = []
    page.on("pageerror", lambda e: errs.append(str(e)))
    page.goto(url)
    page.wait_for_timeout(600)
    check("豆包奶豆" in page.locator('#avatarName').inner_text(), "已登录：顶部胶囊显示用户名", page.locator('#avatarName').inner_text())
    ctxbar = page.locator('#contextBar').inner_text().replace("\n", " ")
    check("我的策略" in ctxbar and "豆包奶豆" in ctxbar and "已同步三个游戏的账号数据" in ctxbar, "登录后进入我的策略语境卡", ctxbar)
    tabs = page.locator('#gameTabs').inner_text().replace("\n", " ")
    check("捕碳 3" in tabs and "microRTS 6" in tabs and "坦克混战 2" in tabs, "我的策略：三标签计数 3 / 6 / 2（mine 取全量）", tabs)
    check(page.locator('#list .card').count() == 3, "我的捕碳 3 张卡", page.locator('#list .card').count())
    summ = page.locator('#summary').inner_text().replace("\n", " | ")
    check("#1" in summ and "3674.6" in summ and "± 55.3" in summ, "我的捕碳汇总 #1 / 展示分 3674.6 ± 55.3", summ)
    check(all(t in summ for t in ["综合榜", "轻量榜", "极速榜"]) and "大模型" not in summ, "我的捕碳汇总显示综合/轻量/极速三榜最佳", summ)
    mine_best = [" ".join(x.split()) for x in page.locator('#summary .carbon-best-grid .mr-best-cell').all_inner_texts()]
    check(mine_best == ["综合榜 #1 .豆神 v2.5 pro", "轻量榜 #1 豆神 v4.2pro", "极速榜 #1 .豆神 v2.5 pro"],
          "我的捕碳三榜最佳格：综合 #1 / 轻量 #1 / 极速 #1", mine_best)
    mcards = page.locator('#list .card')
    mcards0 = [" ".join(x.split()) for x in mcards.nth(0).locator('.carbon-rank-strip .mr-rank-cell').all_inner_texts()]
    mcards1 = [" ".join(x.split()) for x in mcards.nth(1).locator('.carbon-rank-strip .mr-rank-cell').all_inner_texts()]
    mcards2 = [" ".join(x.split()) for x in mcards.nth(2).locator('.carbon-rank-strip .mr-rank-cell').all_inner_texts()]
    # 默认按综合榜名次排序：#1 .豆神 / #2 Daoloth / #4 豆神 v4.2pro
    check(mcards0 == ["综合 #1 3674.6", "轻量 — —", "极速 #1 42.5 ms"], "我的捕碳卡片1 三榜条：综合 #1 / 极速 #1 42.5 ms", mcards0)
    check(mcards1 == ["综合 #2 3662.0", "轻量 — —", "极速 #2 57.8 ms"], "我的捕碳卡片2（Daoloth）三榜条：综合 #2 3662.0 / 极速 #2 57.8 ms", mcards1)
    check(mcards2 == ["综合 #4 3371.1", "轻量 #1 3371.1", "极速 — 120.5 ms"], "我的捕碳卡片3（v4.2pro）三榜条：mine 分榜 rank=1 不误当综合，综合 #4 / 轻量 #1 / 极速未上榜 120.5 ms", mcards2)
    page.screenshot(path=os.path.join(SHOTS, "real_05_mine_carbon.png"))
    page.click('#list .card >> nth=0')
    page.wait_for_timeout(350)
    msheet = page.locator('#sheet').inner_text().replace("\n", " | ")
    check(all(t in msheet for t in ["综合榜 | 第 1 名", "轻量榜 | —", "极速榜 | 第 1 名 · 每步 42.5 ms"]) and "大模型" not in msheet, "我的捕碳详情：综合第 1 / 轻量 — / 极速第 1 名与 42.5 ms", msheet[:1100])
    mgrid = [" ".join(x.split()) for x in page.locator('#sheet .carbon-board-grid .mr-board-cell').all_inner_texts()]
    check(mgrid == ["综合榜 #1 3674.6", "轻量榜 — —", "极速榜 #1 每步 42.5 ms"], "我的捕碳详情三榜排名格", mgrid)
    page.screenshot(path=os.path.join(SHOTS, "real_05b_detail_carbon.png"))
    page.click('#sheetBackdrop', position={"x": 20, "y": 20})
    page.wait_for_timeout(150)
    # 点第二张轻量策略：mine 接口 rank=1 是轻量榜位置，综合榜必须是公开榜 #4
    page.locator('#list .card').filter(has_text="豆神 v4.2pro").click()
    page.wait_for_timeout(350)
    m1sheet = page.locator('#sheet').inner_text().replace("\n", " | ")
    m1grid = [" ".join(x.split()) for x in page.locator('#sheet .carbon-board-grid .mr-board-cell').all_inner_texts()]
    check(m1grid == ["综合榜 #4 3371.1", "轻量榜 #1 3371.1", "极速榜 未上榜 每步 120.5 ms"] and "综合榜 | 第 4 名" in m1sheet and "轻量榜 | 第 1 名" in m1sheet,
          "我的轻量策略详情：综合 #4（公开榜 rank）与轻量 #1（分榜位置）区分正确", (m1grid, m1sheet[:800]))
    page.click('#sheetBackdrop', position={"x": 20, "y": 20})
    page.wait_for_timeout(120)

    page.click('.game-tab[data-tab="mr"]')
    page.wait_for_timeout(350)
    summ_m = page.locator('#summary').inner_text().replace("\n", " | ")
    check("#9" in summ_m and "8×8 榜 · 小肥鱼v786" in summ_m, "microRTS 汇总卡最高排名 #9（跨榜最佳，8×8 榜 · 小肥鱼v786）", summ_m)
    check("2,731.0" in summ_m and "± 38.9" in summ_m and "保守分 · 小肥鱼v791" in summ_m, "microRTS 汇总卡最高保守分 2,731.0 ± 38.9 · 小肥鱼v791", summ_m)
    check(all(t in summ_m for t in ["加权总榜", "#20", "8×8 榜", "#9", "16×16 榜", "#26", "32×32 榜", "#18"]), "microRTS 汇总卡四榜最佳：#20 / #9 / #26 / #18", summ_m)
    check("3,977" in summ_m and "6" in summ_m, "microRTS 汇总卡统计：6 策略 / 3,977 局", summ_m)
    cards_m = page.locator('#list .card')
    check(cards_m.count() == 6, "microRTS 我的策略 6 张卡", cards_m.count())
    m0 = cards_m.nth(0).inner_text().replace("\n", " | ")
    m1 = cards_m.nth(1).inner_text().replace("\n", " | ")
    check("小肥鱼v791" in m0 and "#20" in m0 and "2,731.0" in m0 and "± 38.9" in m0 and "75 / 69 / 71" in m0, "microRTS 卡片1 小肥鱼v791：#20 / 2,731.0 / 75-69-71", m0)
    check(all(t in m0 for t in ["总榜", "#20", "8×8", "#11", "16×16", "#37", "32×32", "#21", "2,815", "2,676", "2,680"]), "microRTS 卡片1 四榜排名条 + 分项分", m0)
    mr_cells = [" ".join(x.split()) for x in cards_m.nth(0).locator('.board-combined .mr-rank-cell').all_inner_texts()]
    check(cards_m.nth(0).locator('.card-subs').count() == 0 and len(mr_cells) == 4, "我的 microRTS 卡片四榜合并为一排四格", mr_cells)
    check(all(t in " | ".join(mr_cells) for t in ["总榜 #20 2,731.0", "8×8 #11 2,815.4", "16×16 #37 2,676.1", "32×32 #21 2,680.2"]), "我的 microRTS 每格同时显示名次与分数", mr_cells)
    check("小肥鱼v786" in m1 and "#21" in m1 and "#9" in m1 and "#38" in m1 and "#32" in m1, "microRTS 卡片2 小肥鱼v786：总#21 / 8#9 / 16#38 / 32#32", m1)
    page.screenshot(path=os.path.join(SHOTS, "real_06_mine_mr.png"))
    page.click('#list .card >> nth=0')
    page.wait_for_timeout(350)
    sheet = page.locator('#sheet').inner_text().replace("\n", " | ")
    check("保守分" in sheet and "估计分 2,769.8" in sheet and "2,731.0" in sheet and "加权总榜" in sheet and "第 20 名" in sheet, "microRTS 详情：2,731.0 / 估计分 2,769.8 / 加权总榜第 20 名", sheet[:360])
    check("各榜排名" in sheet and all(t in sheet for t in ["#20", "#11", "#37", "#21"]), "microRTS 详情：各榜排名四格 #20/#11/#37/#21", sheet[:560])
    check(all(t in sheet for t in ["8×8 榜 | 第 11 名", "16×16 榜 | 第 37 名", "32×32 榜 | 第 21 名"]), "microRTS 详情：策略信息每榜一行名次", sheet[:1000])
    page.screenshot(path=os.path.join(SHOTS, "real_06b_detail_mr.png"))
    page.click('#sheetBackdrop', position={"x": 20, "y": 20})
    page.wait_for_timeout(150)

    page.click('.game-tab[data-tab="tanks"]')
    page.wait_for_timeout(350)
    # mine 接口内部序号是 1、2，APK 必须用公开榜映射成四榜真实名次
    t_cards = page.locator('#list .card')
    check(t_cards.count() == 2, "我的坦克 2 张卡", t_cards.count())
    tsumm = page.locator('#summary').inner_text().replace("\n", " | ")
    check("#41" in tsumm and "2 人榜 · XFY-6PJ05" in tsumm, "我的坦克汇总最高排名 #41（2 人榜 · XFY-6PJ05）", tsumm)
    check("1,262.1" in tsumm and "± 163.3" in tsumm and "XFY-6PJ05" in tsumm, "我的坦克汇总最高天梯分 1,262.1 ± 163.3", tsumm)
    check(all(t in tsumm for t in ["综合榜", "#49", "2 人榜", "#41", "4 人榜", "#55", "6 人榜", "#75"]), "我的坦克汇总四榜最佳：#49 / #41 / #55 / #75", tsumm)
    t0 = t_cards.nth(0).inner_text().replace("\n", " | ")
    t1 = t_cards.nth(1).inner_text().replace("\n", " | ")
    check("XFY-6PJ05" in t0 and "#49" in t0 and "1,262.1" in t0 and "#41" in t0 and "#55" in t0 and "#75" in t0, "我的坦克首卡 XFY-6PJ05：综合#49 / 2人#41 / 4人#55 / 6人#75", t0)
    check("XFY-6PJ01" in t1 and "#64" in t1 and "1,200.0" in t1 and "#55" in t1 and "#72" in t1 and "#87" in t1, "我的坦克第二卡 XFY-6PJ01：综合#64 / 2人#55 / 4人#72 / 6人#87", t1)
    check("#1" not in t0 and "1,262" in t0 and "#2" not in t1 and "#64" in t1, "我的坦克卡片不再显示内部序号 #1/#2", (t0[:100], t1[:100]))
    check(all(t in t0 for t in ["1,311.5", "1,255.3", "1,219.5"]), "我的坦克首卡同一排含各榜分数：1,262.1 / 1,311.5 / 1,255.3 / 1,219.5", t0)
    check(t_cards.nth(0).locator('.card-subs').count() == 0 and t_cards.nth(0).locator('.board-combined .mr-rank-cell').count() == 4, "我的坦克卡片四榜合并为一排四格", t0)
    mine_cells = [" ".join(x.split()) for x in t_cards.nth(0).locator('.board-combined .mr-rank-cell').all_inner_texts()]
    check(all(t in " | ".join(mine_cells) for t in ["#49", "1,262.1", "#41", "1,311.5", "#55", "1,255.3", "#75", "1,219.5"]), "我的坦克每格同时显示名次与分数", mine_cells)
    page.screenshot(path=os.path.join(SHOTS, "real_07_mine_tanks.png"))
    page.click('#list .card >> nth=0')
    page.wait_for_timeout(350)
    tsheet = page.locator('#sheet').inner_text().replace("\n", " | ")
    check("各榜排名" in tsheet and all(t in tsheet for t in ["第 49 名", "第 41 名", "第 55 名", "第 75 名"]), "我的坦克详情四榜真实名次 #49 / #41 / #55 / #75", tsheet[:620])
    check("综合榜 | 第 49 名" in tsheet and "2 人榜 | 第 41 名" in tsheet and "4 人榜 | 第 55 名" in tsheet and "6 人榜 | 第 75 名" in tsheet, "我的坦克策略信息每榜一行真实名次", tsheet[:1200])
    check("综合榜 | 第 1 名" not in tsheet and "综合榜 | 第 2 名" not in tsheet, "我的坦克详情不把内部序号当综合榜第 1/2 名", tsheet[:1000])
    mslot4 = page.locator('#sheet .tank-rank-slot[data-rank-slot="4"]').inner_text().replace("\n", " | ")
    mslot6 = page.locator('#sheet .tank-rank-slot[data-rank-slot="6"]').inner_text().replace("\n", " | ")
    check(all(t in mslot4 for t in ["2 局 · 冠军率 50.0%", "第 1 名 | 1次", "第 2 名 | 0次", "第 3 名 | 1次", "第 4 名 | 0次"]), "我的坦克 4 人局名次统计（2 局：1 次第 1、1 次第 3）", mslot4)
    check(all(t in mslot6 for t in ["2 局 · 冠军率 50.0%", "第 1 名 | 1次", "第 4 名 | 1次", "第 6 名 | 0次"]), "我的坦克 6 人局名次统计（2 局：1 次第 1、1 次第 4）", mslot6)
    page.screenshot(path=os.path.join(SHOTS, "real_07b_detail_tanks.png"))
    page.click('#sheetBackdrop', position={"x": 20, "y": 20})
    page.wait_for_timeout(150)
    check(not errs, "登录流程无 JS 运行时报错", errs)
    ctx.close()


def run_ui_manage_test(browser, url):
    print("== D. 自有策略管理：删除 / 开源 / 取消开源 ==")
    ctx = browser.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=2, is_mobile=True, has_touch=True, locale="zh-CN")
    ctx.add_init_script(build_real_mock("豆包奶豆"))
    page = ctx.new_page()
    errs = []
    page.on("pageerror", lambda e: errs.append(str(e)))
    page.goto(url)
    page.wait_for_timeout(700)

    flags = page.evaluate("""() => {
      const app = window.__app;
      const hex = 'a'.repeat(32);
      const pub = app.mapCarbon({id: hex, name: 'pub', is_public: true, rating: 1000});
      const pub1 = app.mapMr({id: hex, name: 'pub1', is_public: 1, score: 1000});
      const origin = app.mapTanks({id: hex, name: 'origin', is_public: true, origin: true});
      const builtin = app.mapCarbon({id: hex, name: 'builtin', is_public: true, builtin: true});
      const archived = app.mapCarbon({id: hex, name: 'archived', is_public: true, archived: true});
      const badId = app.mapCarbon({id: 'not-a-hex-id', name: 'bad', is_public: true});
      return {
        pubShared: app.isShared(pub), pubEditable: pub.editable, pubPublic: pub.isPublic,
        pub1Shared: app.isShared(pub1), pub1Editable: pub1.editable,
        originEditable: origin.editable, originShared: app.isShared(origin),
        builtinEditable: builtin.editable, archivedEditable: archived.editable,
        badIdShared: app.isShared(badId),
        plainEditable: app.mapCarbon({id: hex, name: 'plain'}).editable
      };
    }""")
    check(flags["pubPublic"] is True and flags["pubEditable"] is True and flags["pubShared"] is True, "映射：32 位 hex + is_public=true → 可编辑且已开源", flags)
    check(flags["pub1Shared"] is True and flags["pub1Editable"] is True, "映射：is_public=1 也视为已开源（microRTS）", flags)
    check(flags["originEditable"] is False and flags["originShared"] is False, "映射：origin 策略不可编辑且不算已开源", flags)
    check(flags["builtinEditable"] is False and flags["archivedEditable"] is False, "映射：builtin / archived 策略不可编辑", flags)
    check(flags["badIdShared"] is False and flags["plainEditable"] is True, "isShared：非 32 位 hex id 不显示已开源；普通行可编辑", flags)

    # --- 捕碳：详情按钮 + 取消确认 + 返回键 + 开源成功（含忙碌态） ---
    page.click('#list .card >> nth=0')
    page.wait_for_timeout(300)
    first_id = page.locator('#list .card').nth(0).get_attribute('data-id')
    first_name = page.locator('#list .card').nth(0).locator('.card-name').inner_text()
    sheet = page.locator('#sheet').inner_text().replace("\n", " | ")
    check("开源状态 | 源码私有" in sheet and "开源" in sheet and "删除" in sheet, "捕碳私有策略详情：显示源码私有 + 开源/删除按钮", sheet[:500])
    check(page.locator('#sheet [data-act="visibility"]').inner_text() == "开源" and page.locator('#sheet [data-act="delete"]').inner_text() == "删除", "按钮文案：开源 / 删除")
    check(page.locator('#sheet .tag.lime').count() == 0, "私有策略详情不显示「已开源」标签")

    page.click('#sheet [data-act="visibility"]')
    page.wait_for_timeout(120)
    check(page.locator('#actionDialog').is_visible() and page.locator('#actionDialogBackdrop').is_visible(), "点击开源 → 显示确认弹框与遮罩")
    check(page.locator('#actionDialogTitle').inner_text() == "确认开源「%s」？" % first_name, "开源确认标题与官网一致（含策略名）", page.locator('#actionDialogTitle').inner_text())
    check("开源后，其他人可以查看和下载你的策略源码。请先确认代码中没有密钥或私人信息。" in page.locator('#actionDialogText').inner_text(), "开源风险提示文案完整")
    check(page.locator('#actionConfirmBtn').inner_text() == "确认开源" and page.locator('#actionCancelBtn').inner_text() == "取消", "开源确认按钮：确认开源 / 取消")
    page.screenshot(path=os.path.join(SHOTS, "manage_01_publish_confirm.png"))
    page.click('#actionCancelBtn')
    page.wait_for_timeout(100)
    check(page.locator('#actionDialog').is_hidden() and page.locator('#sheet').is_visible(), "点击取消：关闭确认弹框，保留详情弹层")
    check(page.evaluate("window.__MOCK_POSTS__.length") == 0, "取消确认不发送任何写请求")

    page.click('#sheet [data-act="visibility"]')
    page.wait_for_timeout(100)
    page.evaluate("window.__handleBack()")
    page.wait_for_timeout(100)
    check(page.locator('#actionDialog').is_hidden() and page.locator('#sheet').is_visible(), "安卓返回键先关闭确认弹框，不关闭详情")

    page.click('#sheet [data-act="visibility"]')
    page.wait_for_timeout(80)
    page.evaluate("window.__MOCK_POST_DELAY__ = 500")
    page.click('#actionConfirmBtn')
    page.wait_for_timeout(90)
    check(page.locator('#actionConfirmBtn').is_disabled() and page.locator('#actionConfirmBtn').inner_text() == "正在处理…", "提交中：确认按钮禁用并显示「正在处理…」", page.locator('#actionConfirmBtn').inner_text())
    check(page.locator('#actionCancelBtn').is_disabled(), "提交中：取消按钮禁用")
    page.evaluate("window.__handleBack()")
    page.wait_for_timeout(50)
    check(page.locator('#actionDialog').is_visible(), "提交中：返回键不会关闭确认弹框")
    page.wait_for_timeout(520)
    posts = page.evaluate("window.__MOCK_POSTS__")
    check(len(posts) == 1 and posts[0]["method"] == "POST" and posts[0]["path"] == "/api/strategies/%s/visibility" % first_id, "捕碳开源 POST 路径与官网一致", posts)
    check(posts[0]["csrf"] == "mockcsrf-real" and json.loads(posts[0]["body"] or "{}") == {"is_public": True}, "捕碳开源携带 X-CSRF-Token 且 body={is_public:true}", (posts[0]["csrf"], posts[0]["body"]))
    check(page.locator('#actionDialog').is_hidden(), "开源成功：关闭确认弹框")
    sheet = page.locator('#sheet').inner_text().replace("\n", " | ")
    check("已开源" in sheet and "取消开源" in sheet and "已开源 · 可查看和下载源码" in sheet, "开源成功：详情即时显示已开源与取消开源按钮", sheet[:600])
    check(page.locator('#sheet .tag.lime').count() == 1, "开源成功：详情出现「已开源」标签")
    check(page.evaluate("window.__app.state.data.carbon.find(s => s.id === '%s').isPublic" % first_id) is True, "开源成功：本地 state.isPublic 立即更新")
    cache = page.evaluate("JSON.parse(localStorage.getItem('cl_cache_v3_mine'))")
    check(any(x["id"] == first_id and x.get("isPublic") is True for x in cache["data"]["carbon"]), "开源成功：本地缓存同步更新")
    check("已开源" in page.locator('#toast').inner_text(), "开源成功：toast 提示已开源", page.locator('#toast').inner_text())
    page.screenshot(path=os.path.join(SHOTS, "manage_02_published_detail.png"))

    # --- 取消开源 ---
    page.evaluate("window.__MOCK_POST_DELAY__ = 0")
    page.click('#sheet [data-act="visibility"]')
    page.wait_for_timeout(100)
    check(page.locator('#actionDialogTitle').inner_text() == "确认取消开源「%s」？" % first_name, "取消开源确认标题（含策略名）", page.locator('#actionDialogTitle').inner_text())
    check("其他人将不能再下载这份源码。已经下载的副本无法收回。" in page.locator('#actionDialogText').inner_text(), "取消开源风险提示文案完整")
    check(page.locator('#actionConfirmBtn').inner_text() == "确认取消开源", "取消开源确认按钮文案", page.locator('#actionConfirmBtn').inner_text())
    page.click('#actionConfirmBtn')
    page.wait_for_timeout(240)
    posts = page.evaluate("window.__MOCK_POSTS__")
    check(len(posts) == 2 and posts[1]["path"] == "/api/strategies/%s/visibility" % first_id and json.loads(posts[1]["body"] or "{}") == {"is_public": False}, "取消开源 POST 同路径，body={is_public:false}", posts)
    sheet = page.locator('#sheet').inner_text().replace("\n", " | ")
    check("源码私有" in sheet and page.locator('#sheet .tag.lime').count() == 0 and page.locator('#sheet [data-act="visibility"]').inner_text() == "开源", "取消开源成功：详情恢复源码私有 / 开源按钮", sheet[:600])
    check(page.evaluate("window.__app.state.data.carbon.find(s => s.id === '%s').isPublic" % first_id) is False, "取消开源成功：本地 state.isPublic 更新为 false")

    # --- 删除确认文案 + 错误处理（500 / 404 / 断网） ---
    page.click('#sheet [data-act="delete"]')
    page.wait_for_timeout(100)
    check(page.locator('#actionDialogTitle').inner_text() == "确认删除「%s」？" % first_name, "删除确认标题（含策略名）", page.locator('#actionDialogTitle').inner_text())
    check("删除后将退出比赛，历史对局保留。提交次数不会返还，策略名不能重用。此操作无法撤销。" in page.locator('#actionDialogText').inner_text(), "删除风险提示文案完整")
    check(page.locator('#actionConfirmBtn').inner_text() == "确认删除" and "danger" in page.locator('#actionConfirmBtn').get_attribute('class'), "删除确认按钮为危险样式「确认删除」")
    page.screenshot(path=os.path.join(SHOTS, "manage_03_delete_confirm.png"))

    page.evaluate("window.__MOCK_FAIL_NEXT__ = {status: 500, error: '服务器开小差了'}")
    page.click('#actionConfirmBtn')
    page.wait_for_timeout(220)
    check(page.locator('#actionDialog').is_visible() and page.locator('#actionDialogError').inner_text() == "服务器开小差了", "服务端失败：错误显示在弹框内并保留弹框", page.locator('#actionDialogError').inner_text())
    check(not page.locator('#actionConfirmBtn').is_disabled() and page.locator('#actionConfirmBtn').inner_text() == "确认删除", "失败后按钮恢复可用，可重试")
    check(page.locator('#list .card').count() == 3, "失败后列表策略未被误删")

    page.evaluate("window.__MOCK_FAIL_NEXT__ = {status: 404, error: 'not found'}")
    page.click('#actionConfirmBtn')
    page.wait_for_timeout(220)
    check(page.locator('#actionDialogError').inner_text() == "策略不存在或已被删除，请刷新列表。", "404 统一提示策略不存在或已被删除", page.locator('#actionDialogError').inner_text())

    page.evaluate("window.__MOCK_FAIL_NEXT__ = {status: 0, error: ''}")
    page.click('#actionConfirmBtn')
    page.wait_for_timeout(220)
    check(page.locator('#actionDialogError').inner_text() == "连接中断，请先刷新列表确认结果。", "网络中断统一提示先刷新列表确认结果", page.locator('#actionDialogError').inner_text())
    page.click('#actionCancelBtn')
    page.wait_for_timeout(100)
    page.click('#sheetBackdrop', position={"x": 20, "y": 20})
    page.wait_for_timeout(150)

    # --- 捕碳：真正删除第二张卡 ---
    second = page.locator('#list .card').nth(1)
    second_id = second.get_attribute('data-id')
    second_name = second.locator('.card-name').inner_text()
    second.click()
    page.wait_for_timeout(250)
    page.click('#sheet [data-act="delete"]')
    page.wait_for_timeout(100)
    page.click('#actionConfirmBtn')
    page.wait_for_timeout(260)
    posts = page.evaluate("window.__MOCK_POSTS__")
    last = posts[-1]
    check(last["method"] == "POST" and last["path"] == "/api/strategies/%s/delete" % second_id and json.loads(last["body"] or "{}") == {}, "捕碳删除 POST 路径与官网一致，body={}", last)
    check(page.locator('#actionDialog').is_hidden() and page.locator('#sheet').is_hidden(), "删除成功：关闭确认弹框与详情弹层")
    check(page.locator('#list .card').count() == 2, "删除成功：列表立即移除该策略卡", page.locator('#list .card').count())
    check(page.evaluate("window.__app.state.data.carbon.length") == 2 and page.evaluate("window.__app.state.data.carbon.some(s => s.id === '%s')" % second_id) is False, "删除成功：state.data 同步移除")
    cache = page.evaluate("JSON.parse(localStorage.getItem('cl_cache_v3_mine'))")
    check(len(cache["data"]["carbon"]) == 2 and all(x["id"] != second_id for x in cache["data"]["carbon"]), "删除成功：本地缓存同步移除")
    check(("「%s」已删除" % second_name) in page.locator('#toast').inner_text(), "删除成功：toast 提示已删除", page.locator('#toast').inner_text())
    page.screenshot(path=os.path.join(SHOTS, "manage_04_after_delete.png"))

    # --- 非可编辑策略不显示管理按钮 ---
    page.evaluate("""() => {
      const s = window.__app.mapCarbon({id: 'b'.repeat(32), name: '内置策略', builtin: true, is_public: true, rating: 1000});
      window.__app.state.data.carbon.push(s);
      window.__app.openDetail('carbon', s.id);
    }""")
    page.wait_for_timeout(180)
    check(page.locator('#sheet [data-act="delete"]').count() == 0 and page.locator('#sheet [data-act="visibility"]').count() == 0, "内置策略详情不显示删除 / 开源按钮")
    page.click('#sheetBackdrop', position={"x": 20, "y": 20})
    page.wait_for_timeout(120)
    page.evaluate("window.__app.state.data.carbon.pop()")

    # --- microRTS：开源 + 删除 ---
    page.click('.game-tab[data-tab="mr"]')
    page.wait_for_timeout(300)
    mr_before = page.locator('#list .card').count()
    mr_id = page.locator('#list .card').nth(0).get_attribute('data-id')
    page.click('#list .card >> nth=0')
    page.wait_for_timeout(250)
    page.click('#sheet [data-act="visibility"]')
    page.wait_for_timeout(100)
    page.click('#actionConfirmBtn')
    page.wait_for_timeout(240)
    posts = page.evaluate("window.__MOCK_POSTS__")
    last = posts[-1]
    check(last["path"] == "/api/microrts/strategies/%s/visibility" % mr_id and json.loads(last["body"] or "{}") == {"is_public": True} and last["csrf"] == "mockcsrf-real", "microRTS 开源调用 /api/microrts/.../visibility + CSRF", last)
    check("已开源" in page.locator('#sheet').inner_text(), "microRTS 开源成功：详情显示已开源")
    page.click('#sheet [data-act="delete"]')
    page.wait_for_timeout(100)
    page.click('#actionConfirmBtn')
    page.wait_for_timeout(260)
    posts = page.evaluate("window.__MOCK_POSTS__")
    last = posts[-1]
    check(last["path"] == "/api/microrts/strategies/%s/delete" % mr_id and json.loads(last["body"] or "{}") == {}, "microRTS 删除调用 /api/microrts/.../delete", last)
    check(page.locator('#list .card').count() == mr_before - 1 and page.locator('#sheet').is_hidden(), "microRTS 删除成功：卡片减少且关闭详情", page.locator('#list .card').count())

    # --- 坦克：开源 + 删除 ---
    page.click('.game-tab[data-tab="tanks"]')
    page.wait_for_timeout(300)
    tank_before = page.locator('#list .card').count()
    tank_id = page.locator('#list .card').nth(0).get_attribute('data-id')
    page.click('#list .card >> nth=0')
    page.wait_for_timeout(250)
    page.click('#sheet [data-act="visibility"]')
    page.wait_for_timeout(100)
    page.click('#actionConfirmBtn')
    page.wait_for_timeout(240)
    posts = page.evaluate("window.__MOCK_POSTS__")
    last = posts[-1]
    check(last["path"] == "/api/tanks/strategies/%s/visibility" % tank_id and json.loads(last["body"] or "{}") == {"is_public": True}, "坦克开源调用 /api/tanks/.../visibility", last)
    page.click('#sheet [data-act="delete"]')
    page.wait_for_timeout(100)
    page.click('#actionConfirmBtn')
    page.wait_for_timeout(260)
    posts = page.evaluate("window.__MOCK_POSTS__")
    last = posts[-1]
    check(last["path"] == "/api/tanks/strategies/%s/delete" % tank_id and json.loads(last["body"] or "{}") == {}, "坦克删除调用 /api/tanks/.../delete", last)
    check(page.locator('#list .card').count() == tank_before - 1, "坦克删除成功：卡片减少", page.locator('#list .card').count())

    # --- 点击遮罩关闭确认弹框（未提交时） ---
    page.click('#list .card >> nth=0')
    page.wait_for_timeout(250)
    page.click('#sheet [data-act="delete"]')
    page.wait_for_timeout(100)
    page.click('#actionDialogBackdrop', position={"x": 10, "y": 10})
    page.wait_for_timeout(100)
    check(page.locator('#actionDialog').is_hidden() and page.locator('#sheet').is_visible(), "点击遮罩关闭确认弹框，保留详情且不提交")
    page.click('#sheetBackdrop', position={"x": 20, "y": 20})
    page.wait_for_timeout(120)

    # --- 320px 窄屏：详情管理按钮 + 删除确认弹框不溢出 ---
    narrow = browser.new_context(viewport={"width": 320, "height": 568}, device_scale_factor=2, is_mobile=True, has_touch=True, locale="zh-CN")
    narrow.add_init_script(build_real_mock("豆包奶豆"))
    npage = narrow.new_page()
    nerrs = []
    npage.on("pageerror", lambda e: nerrs.append(str(e)))
    npage.goto(url)
    npage.wait_for_timeout(650)
    npage.click('#list .card >> nth=0')
    npage.wait_for_timeout(250)
    nov1 = npage.evaluate("Math.max(document.documentElement.scrollWidth, document.body.scrollWidth) - window.innerWidth")
    check(nov1 <= 0, "320px 自有策略详情无横向溢出", nov1)
    npage.click('#sheet [data-act="delete"]')
    npage.wait_for_timeout(120)
    nov2 = npage.evaluate("Math.max(document.documentElement.scrollWidth, document.body.scrollWidth) - window.innerWidth")
    box = npage.locator('#actionDialog').bounding_box()
    check(nov2 <= 0 and box and box["x"] >= 0 and box["x"] + box["width"] <= 320.5, "320px 删除确认弹框位于屏内且无横向溢出", (nov2, box))
    check(npage.locator('#actionConfirmBtn').is_visible() and npage.locator('#actionCancelBtn').is_visible(), "320px 确认弹框双按钮完整可见")
    npage.screenshot(path=os.path.join(SHOTS, "manage_05_narrow_delete_confirm.png"))
    check(not nerrs, "320px 管理弹框无 JS 报错", nerrs)
    narrow.close()
    # 回到坦克 tab（重新打开列表，前面已关闭详情）
    page.click('.game-tab[data-tab="tanks"]')
    page.wait_for_timeout(200)

    # --- 会话失效 401：关闭弹框并按已有流程处理登录过期 ---
    page.click('#list .card >> nth=0')
    page.wait_for_timeout(250)
    page.click('#sheet [data-act="delete"]')
    page.wait_for_timeout(100)
    page.evaluate("window.__MOCK_FAIL_NEXT__ = {status: 401, error: '请先登录。'}")
    page.click('#actionConfirmBtn')
    page.wait_for_timeout(320)
    check(page.locator('#actionDialog').is_hidden(), "401：关闭确认弹框")
    check(page.evaluate("window.__app.state.user") is None and page.locator('#loginForm').count() == 1, "401：退出登录并显示登录面板")
    check(not errs, "管理功能测试无 JS 运行时报错", errs)
    ctx.close()


def run_ui_strategy_actions_test(browser, url):
    print("== D2. 策略操作：追加评测 / 下线 / 恢复参赛 ==")
    ctx = browser.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=2, is_mobile=True, has_touch=True, locale="zh-CN")
    ctx.add_init_script(build_real_mock("豆包奶豆"))
    page = ctx.new_page()
    errs = []
    page.on("pageerror", lambda e: errs.append(str(e)))
    page.goto(url)
    page.wait_for_timeout(700)

    mapped = page.evaluate("""() => {
      const s = window.__app.mapTanks({id: 'c'.repeat(32), name: 'S', status: 'suspended', phase: 'placement', qualified: false, games: 5, pending_request: true, ratings: {}, overall_rating: 1200});
      return {status: s.status, label: s.statusLabel, phase: s.phase, activePhase: s.activePhase, pending: s.pendingRequest};
    }""")
    check(mapped == {"status": "suspended", "label": "已下线", "phase": "已下线", "activePhase": "定级中 · 5 局", "pending": True}, "映射：初始已下线策略保留 activePhase 与 pending_request", mapped)

    # --- 捕碳：不显示追加评测 / 上下线 ---
    page.click('#list .card >> nth=0')
    page.wait_for_timeout(220)
    check(page.locator('#sheet [data-act="challenge"]').count() == 0 and page.locator('#sheet [data-act="suspend"]').count() == 0 and page.locator('#sheet [data-act="resume"]').count() == 0, "捕碳详情不显示追加评测 / 上下线按钮")
    page.click('#sheetBackdrop', position={"x": 20, "y": 20})
    page.wait_for_timeout(120)

    # --- microRTS：追加评测确认 → 成功后禁用并保存 pendingRequest ---
    page.click('.game-tab[data-tab="mr"]')
    page.wait_for_timeout(300)
    mr_id = page.locator('#list .card').nth(0).get_attribute('data-id')
    mr_name = page.locator('#list .card').nth(0).locator('.card-name').inner_text()
    page.click('#list .card >> nth=0')
    page.wait_for_timeout(260)
    acts = page.evaluate("[...document.querySelectorAll('#sheet .detail-actions .manage-row button')].map(b => b.getAttribute('data-act'))")
    check(acts == ["challenge", "visibility", "delete"], "microRTS 自有策略详情：追加评测 / 开源 / 删除三按钮", acts)
    check(page.locator('#sheet .manage-row.cols-3').count() == 1 and page.locator('#sheet [data-act="challenge"]').inner_text() == "追加评测", "microRTS 按钮一行三列且追加评测可见")
    check(page.evaluate("Math.max(document.documentElement.scrollWidth, document.body.scrollWidth) - window.innerWidth") <= 0, "microRTS 详情三按钮无横向溢出")

    page.click('#sheet [data-act="challenge"]')
    page.wait_for_timeout(120)
    check(page.locator('#actionDialog').is_visible(), "点击追加评测显示确认弹框")
    check(page.locator('#actionDialogTitle').inner_text() == "确认追加评测「%s」？" % mr_name, "追加评测确认标题含策略名", page.locator('#actionDialogTitle').inner_text())
    check(page.locator('#actionDialogText').inner_text() == "将为该策略申请新一轮评测，成功后会占用相应的追加评测额度。", "追加评测提示文案与官网一致", page.locator('#actionDialogText').inner_text())
    check(page.locator('#actionConfirmBtn').inner_text() == "确认追加评测" and "primary" in page.locator('#actionConfirmBtn').get_attribute('class'), "追加评测确认按钮文案与样式")
    page.screenshot(path=os.path.join(SHOTS, "actions_01_mr_challenge_confirm.png"))
    page.click('#actionCancelBtn')
    page.wait_for_timeout(100)
    check(page.locator('#actionDialog').is_hidden() and page.evaluate("window.__MOCK_POSTS__.length") == 0, "取消追加评测不发送请求")

    page.click('#sheet [data-act="challenge"]')
    page.wait_for_timeout(80)
    page.click('#actionConfirmBtn')
    page.wait_for_timeout(260)
    posts = page.evaluate("window.__MOCK_POSTS__")
    check(len(posts) == 1 and posts[0]["method"] == "POST" and posts[0]["path"] == "/api/microrts/challenge", "microRTS 追加评测 POST /api/microrts/challenge", posts)
    check(json.loads(posts[0]["body"] or "{}") == {"id": mr_id} and posts[0]["csrf"] == "mockcsrf-real", "microRTS 追加评测 body={id} 且带 CSRF", posts[0])
    check(page.locator('#actionDialog').is_hidden() and ("「%s」已申请追加评测" % mr_name) in page.locator('#toast').inner_text(), "追加评测成功：关闭弹框并 toast 提示", page.locator('#toast').inner_text())
    check(page.locator('#sheet [data-act="challenge"]').is_disabled() and page.locator('#sheet [data-act="challenge"]').inner_text() == "已申请评测", "追加评测成功：按钮禁用并显示已申请评测")
    sheet = page.locator('#sheet').inner_text().replace("\n", " | ")
    check("追加评测 | 已申请，等待处理" in sheet, "追加评测成功：详情显示申请处理中", sheet[:700])
    check(page.evaluate("window.__app.state.data.mr.find(s => s.id === '%s').pendingRequest" % mr_id) is True, "追加评测成功：本地 pendingRequest 立即更新")
    cache = page.evaluate("JSON.parse(localStorage.getItem('cl_cache_v3_mine'))")
    check(any(x["id"] == mr_id and x.get("pendingRequest") is True for x in cache["data"]["mr"]), "追加评测成功：本地缓存同步 pendingRequest")
    page.screenshot(path=os.path.join(SHOTS, "actions_02_mr_pending.png"))

    # 禁用按钮点击不发请求 / 不弹框；直接重开也给出 toast 拦截
    before = page.evaluate("window.__MOCK_POSTS__.length")
    page.locator('#sheet [data-act="challenge"]').evaluate("el => el.click()")
    page.wait_for_timeout(120)
    check(page.locator('#actionDialog').is_hidden() and page.evaluate("window.__MOCK_POSTS__.length") == before, "已申请评测按钮禁用，不会重复提交")
    page.evaluate("window.__app.openActionDialog('challenge', 'mr', '%s')" % mr_id)
    page.wait_for_timeout(120)
    check(page.locator('#actionDialog').is_hidden() and "正在处理中" in page.locator('#toast').inner_text(), "重复追加评测被拦截并提示申请正在处理中", page.locator('#toast').inner_text())

    # --- microRTS 第二个策略：服务端拒绝时保留弹框且可重试 ---
    page.click('#sheetBackdrop', position={"x": 20, "y": 20})
    page.wait_for_timeout(120)
    mr2_id = page.locator('#list .card').nth(1).get_attribute('data-id')
    mr2_name = page.locator('#list .card').nth(1).locator('.card-name').inner_text()
    page.click('#list .card >> nth=1')
    page.wait_for_timeout(240)
    page.click('#sheet [data-act="challenge"]')
    page.wait_for_timeout(80)
    page.evaluate("window.__MOCK_FAIL_NEXT__ = {status: 500, error: '追加评测额度不足'}")
    page.click('#actionConfirmBtn')
    page.wait_for_timeout(240)
    check(page.locator('#actionDialog').is_visible() and page.locator('#actionDialogError').inner_text() == "追加评测额度不足", "追加评测服务端失败：错误显示在弹框内", page.locator('#actionDialogError').inner_text())
    check(not page.locator('#actionConfirmBtn').is_disabled() and page.locator('#actionConfirmBtn').inner_text() == "确认追加评测", "追加评测失败后可重试")
    check(page.evaluate("window.__app.state.data.mr.find(s => s.id === '%s').pendingRequest" % mr2_id) is False, "追加评测失败：不误改 pendingRequest")
    page.click('#actionCancelBtn')
    page.wait_for_timeout(100)
    page.click('#sheetBackdrop', position={"x": 20, "y": 20})
    page.wait_for_timeout(120)

    # --- 坦克：四按钮（追加评测 / 开源 / 下线 / 删除） ---
    page.click('.game-tab[data-tab="tanks"]')
    page.wait_for_timeout(300)
    tank_id = page.locator('#list .card').nth(0).get_attribute('data-id')
    tank_name = page.locator('#list .card').nth(0).locator('.card-name').inner_text()
    page.click('#list .card >> nth=0')
    page.wait_for_timeout(320)
    acts = page.evaluate("[...document.querySelectorAll('#sheet .detail-actions .manage-row button')].map(b => b.getAttribute('data-act'))")
    check(acts == ["challenge", "visibility", "suspend", "delete"], "坦克参赛中策略：追加评测 / 开源 / 下线 / 删除四按钮", acts)
    check(page.locator('#sheet [data-act="suspend"]').inner_text() == "下线" and page.locator('#sheet [data-act="resume"]').count() == 0, "坦克参赛中按钮文案为下线，无恢复参赛")
    box_over = page.evaluate("Math.max(document.documentElement.scrollWidth, document.body.scrollWidth) - window.innerWidth")
    check(box_over <= 0, "坦克四按钮详情无横向溢出", box_over)
    page.evaluate("document.getElementById('sheet').scrollTop = 99999")
    page.wait_for_timeout(80)
    page.screenshot(path=os.path.join(SHOTS, "actions_03_tank_active.png"))

    # 下线确认 → 取消 → 确认成功
    page.click('#sheet [data-act="suspend"]')
    page.wait_for_timeout(120)
    check(page.locator('#actionDialogTitle').inner_text() == "确认下线「%s」？" % tank_name, "下线确认标题含策略名", page.locator('#actionDialogTitle').inner_text())
    check(page.locator('#actionDialogText').inner_text() == "策略将暂停参加后续评测，历史对局保留。", "下线提示文案与官网一致", page.locator('#actionDialogText').inner_text())
    check(page.locator('#actionConfirmBtn').inner_text() == "确认下线" and "danger" in page.locator('#actionConfirmBtn').get_attribute('class'), "下线确认按钮文案与危险样式")
    page.screenshot(path=os.path.join(SHOTS, "actions_04_tank_suspend_confirm.png"))
    before = page.evaluate("window.__MOCK_POSTS__.length")
    page.click('#actionCancelBtn')
    page.wait_for_timeout(100)
    check(page.locator('#actionDialog').is_hidden() and page.evaluate("window.__MOCK_POSTS__.length") == before, "取消下线不发送请求")

    active_phase = page.evaluate("window.__app.state.data.tanks.find(s => s.id === '%s').activePhase" % tank_id)
    page.click('#sheet [data-act="suspend"]')
    page.wait_for_timeout(80)
    page.click('#actionConfirmBtn')
    page.wait_for_timeout(280)
    posts = page.evaluate("window.__MOCK_POSTS__")
    last = posts[-1]
    check(last["method"] == "POST" and last["path"] == "/api/tanks/strategies/%s/suspend" % tank_id and json.loads(last["body"] or "{}") == {} and last["csrf"] == "mockcsrf-real", "坦克下线 POST /api/tanks/.../suspend，body={} 且带 CSRF", last)
    check(page.locator('#actionDialog').is_hidden() and ("「%s」已下线" % tank_name) in page.locator('#toast').inner_text(), "下线成功：关闭弹框并 toast 提示", page.locator('#toast').inner_text())
    st = page.evaluate("() => { const s = window.__app.state.data.tanks.find(s => s.id === '%s'); return {status:s.status, label:s.statusLabel, phase:s.phase, activePhase:s.activePhase}; }" % tank_id)
    check(st["status"] == "suspended" and st["label"] == "已下线" and st["phase"] == "已下线" and st["activePhase"] == active_phase, "下线成功：本地状态/阶段更新为已下线并保留原阶段", st)
    sheet = page.locator('#sheet').inner_text().replace("\n", " | ")
    check("已下线" in sheet and "当前阶段 | 已下线" in sheet and "恢复参赛" in sheet and page.locator('#sheet [data-act="challenge"]').count() == 0, "已下线详情：展示已下线、恢复参赛，隐藏追加评测与下线", sheet[:700])
    acts = page.evaluate("[...document.querySelectorAll('#sheet .detail-actions .manage-row button')].map(b => b.getAttribute('data-act'))")
    check(acts == ["visibility", "resume", "delete"] and page.locator('#sheet .manage-row.cols-3').count() == 1, "已下线状态：恢复参赛 / 开源 / 删除三按钮", acts)
    cache = page.evaluate("JSON.parse(localStorage.getItem('cl_cache_v3_mine'))")
    check(any(x["id"] == tank_id and x.get("status") == "suspended" for x in cache["data"]["tanks"]), "下线成功：本地缓存同步状态")
    page.screenshot(path=os.path.join(SHOTS, "actions_05_tank_suspended.png"))

    # 已下线时直接调用非法操作被拦截
    page.evaluate("window.__app.openActionDialog('challenge', 'tanks', '%s')" % tank_id)
    page.wait_for_timeout(100)
    check(page.locator('#actionDialog').is_hidden() and "暂不可追加评测" in page.locator('#toast').inner_text(), "已下线策略不能追加评测（入口校验）", page.locator('#toast').inner_text())
    page.evaluate("window.__app.openActionDialog('suspend', 'tanks', '%s')" % tank_id)
    page.wait_for_timeout(100)
    check(page.locator('#actionDialog').is_hidden() and "只有参赛中的策略可以下线" in page.locator('#toast').inner_text(), "已下线策略不能重复下线（入口校验）", page.locator('#toast').inner_text())

    # 恢复参赛确认 → 成功恢复原阶段
    page.click('#sheet [data-act="resume"]')
    page.wait_for_timeout(120)
    check(page.locator('#actionDialogTitle').inner_text() == "确认恢复参赛「%s」？" % tank_name, "恢复参赛确认标题含策略名", page.locator('#actionDialogTitle').inner_text())
    check(page.locator('#actionDialogText').inner_text() == "策略将重新参与评测和排名。", "恢复参赛提示文案与官网一致", page.locator('#actionDialogText').inner_text())
    check(page.locator('#actionConfirmBtn').inner_text() == "确认恢复参赛" and "primary" in page.locator('#actionConfirmBtn').get_attribute('class'), "恢复参赛确认按钮文案与样式")
    page.click('#actionConfirmBtn')
    page.wait_for_timeout(280)
    posts = page.evaluate("window.__MOCK_POSTS__")
    last = posts[-1]
    check(last["method"] == "POST" and last["path"] == "/api/tanks/strategies/%s/resume" % tank_id and json.loads(last["body"] or "{}") == {}, "坦克恢复参赛 POST /api/tanks/.../resume，body={}", last)
    st = page.evaluate("() => { const s = window.__app.state.data.tanks.find(s => s.id === '%s'); return {status:s.status, label:s.statusLabel, phase:s.phase, activePhase:s.activePhase}; }" % tank_id)
    check(st["status"] == "active" and st["label"] == "在线" and st["phase"] == active_phase and st["phase"] != "已下线", "恢复参赛成功：状态回到在线并恢复原阶段", st)
    check(("「%s」已恢复参赛" % tank_name) in page.locator('#toast').inner_text(), "恢复参赛成功：toast 提示", page.locator('#toast').inner_text())
    acts = page.evaluate("[...document.querySelectorAll('#sheet .detail-actions .manage-row button')].map(b => b.getAttribute('data-act'))")
    check(acts == ["challenge", "visibility", "suspend", "delete"] and page.locator('#sheet [data-act="resume"]').count() == 0, "恢复参赛成功：详情回到四按钮状态", acts)
    page.screenshot(path=os.path.join(SHOTS, "actions_06_tank_resumed.png"))

    # 坦克追加评测
    page.click('#sheet [data-act="challenge"]')
    page.wait_for_timeout(100)
    check(page.locator('#actionDialogTitle').inner_text() == "确认追加评测「%s」？" % tank_name, "坦克追加评测确认标题", page.locator('#actionDialogTitle').inner_text())
    page.click('#actionConfirmBtn')
    page.wait_for_timeout(260)
    posts = page.evaluate("window.__MOCK_POSTS__")
    last = posts[-1]
    check(last["method"] == "POST" and last["path"] == "/api/tanks/challenge" and json.loads(last["body"] or "{}") == {"id": tank_id} and last["csrf"] == "mockcsrf-real", "坦克追加评测 POST /api/tanks/challenge，body={id}", last)
    check(page.locator('#sheet [data-act="challenge"]').is_disabled() and page.locator('#sheet [data-act="challenge"]').inner_text() == "已申请评测", "坦克追加评测成功：按钮禁用并显示已申请评测")
    check(page.evaluate("window.__app.state.data.tanks.find(s => s.id === '%s').pendingRequest" % tank_id) is True and "追加评测 | 已申请，等待处理" in page.locator('#sheet').inner_text().replace("\n", " | "), "坦克追加评测成功：本地 pendingRequest 与详情状态更新")
    check(("「%s」已申请追加评测" % tank_name) in page.locator('#toast').inner_text(), "坦克追加评测成功 toast", page.locator('#toast').inner_text())
    page.evaluate("window.__app.openActionDialog('resume', 'tanks', '%s')" % tank_id)
    page.wait_for_timeout(100)
    check(page.locator('#actionDialog').is_hidden() and "只有已下线的策略可以恢复参赛" in page.locator('#toast').inner_text(), "参赛中策略不能恢复参赛（入口校验）", page.locator('#toast').inner_text())

    # --- 文案翻译覆盖 + 英文界面实际弹框 ---
    tr = page.evaluate("""() => {
      const t = window.CarbonI18N.translate;
      return {
        challenge: t('追加评测'), pending: t('已申请评测'), suspend: t('下线'), resume: t('恢复参赛'),
        dTitle: t('确认追加评测「XFY-6PJ01」？'), dText: t('将为该策略申请新一轮评测，成功后会占用相应的追加评测额度。'), dOk: t('确认追加评测'),
        sTitle: t('确认下线「XFY-6PJ01」？'), sText: t('策略将暂停参加后续评测，历史对局保留。'), sOk: t('确认下线'),
        rTitle: t('确认恢复参赛「XFY-6PJ01」？'), rText: t('策略将重新参与评测和排名。'), rOk: t('确认恢复参赛'),
        sDone: t('「XFY-6PJ01」已下线'), rDone: t('「XFY-6PJ01」已恢复参赛'), cDone: t('「XFY-6PJ01」已申请追加评测'),
        meta: t('已申请，等待处理')
      };
    }""")
    check(tr["challenge"] == "Request evaluation" and tr["pending"] == "Evaluation requested" and tr["suspend"] == "Take offline" and tr["resume"] == "Resume competition", "新按钮文案英文映射", tr)
    check(tr["dTitle"] == "Request evaluation for “XFY-6PJ01”?" and tr["dText"].startswith("This requests a new evaluation round") and tr["sTitle"] == "Take “XFY-6PJ01” offline?" and tr["rTitle"] == "Resume competition for “XFY-6PJ01”?", "追加评测/下线/恢复参赛弹框英文映射", tr)
    check(tr["sDone"] == "“XFY-6PJ01” is now offline" and tr["rDone"] == "“XFY-6PJ01” resumed competition" and tr["cDone"] == "Evaluation requested for “XFY-6PJ01”" and tr["meta"] == "Requested, pending", "操作成功与状态英文映射", tr)

    page.click('#sheetBackdrop', position={"x": 20, "y": 20})
    page.wait_for_timeout(120)
    page.click('#settingsBtn')
    page.wait_for_timeout(160)
    page.click('#langOptions [data-value="en"]')
    page.wait_for_timeout(200)
    page.click('#sheet [data-act="close"]')
    page.wait_for_timeout(120)
    tank2_name = page.locator('#list .card').nth(1).locator('.card-name').inner_text()
    page.click('#list .card >> nth=1')
    page.wait_for_timeout(300)
    check(page.locator('#sheet [data-act="challenge"]').inner_text() == "Request evaluation" and page.locator('#sheet [data-act="suspend"]').inner_text() == "Take offline", "英文界面：新操作按钮翻译生效")
    page.click('#sheet [data-act="suspend"]')
    page.wait_for_timeout(120)
    check(page.locator('#actionDialogTitle').inner_text() == "Take “%s” offline?" % tank2_name and page.locator('#actionDialogText').inner_text() == "The strategy will stop participating in future evaluations; match history is kept." and page.locator('#actionConfirmBtn').inner_text() == "Take offline", "英文界面：下线确认弹框翻译完整", (page.locator('#actionDialogTitle').inner_text(), page.locator('#actionDialogText').inner_text()))
    page.screenshot(path=os.path.join(SHOTS, "actions_07_en_suspend_confirm.png"))
    page.click('#actionCancelBtn')
    page.wait_for_timeout(100)
    check(not errs, "追加评测 / 上下线流程无 JS 报错", errs)
    ctx.close()

    # --- 320px 窄屏：四按钮与三按钮布局不溢出 ---
    narrow = browser.new_context(viewport={"width": 320, "height": 568}, device_scale_factor=2, is_mobile=True, has_touch=True, locale="zh-CN")
    narrow.add_init_script(build_real_mock("豆包奶豆"))
    npage = narrow.new_page()
    nerrs = []
    npage.on("pageerror", lambda e: nerrs.append(str(e)))
    npage.goto(url)
    npage.wait_for_timeout(680)
    npage.click('.game-tab[data-tab="tanks"]')
    npage.wait_for_timeout(300)
    npage.click('#list .card >> nth=0')
    npage.wait_for_timeout(320)
    nov = npage.evaluate("Math.max(document.documentElement.scrollWidth, document.body.scrollWidth) - window.innerWidth")
    boxes = npage.evaluate("[...document.querySelectorAll('#sheet .detail-actions .manage-row button')].map(b => { const r = b.getBoundingClientRect(); return {l:r.left, r:r.right, sw:b.scrollWidth, cw:b.clientWidth}; })")
    check(nov <= 0 and len(boxes) == 4 and all(b["l"] >= 0 and b["r"] <= 320.5 and b["sw"] <= b["cw"] + 1 for b in boxes), "320px 坦克四按钮不溢出且文字完整", (nov, boxes))
    npage.evaluate("document.getElementById('sheet').scrollTop = 99999")
    npage.wait_for_timeout(80)
    npage.screenshot(path=os.path.join(SHOTS, "actions_08_narrow_tank_active.png"))
    npage.click('#sheet [data-act="suspend"]')
    npage.wait_for_timeout(100)
    npage.click('#actionConfirmBtn')
    npage.wait_for_timeout(260)
    nov2 = npage.evaluate("Math.max(document.documentElement.scrollWidth, document.body.scrollWidth) - window.innerWidth")
    boxes2 = npage.evaluate("[...document.querySelectorAll('#sheet .detail-actions .manage-row button')].map(b => { const r = b.getBoundingClientRect(); return {l:r.left, r:r.right, sw:b.scrollWidth, cw:b.clientWidth, t:b.innerText}; })")
    check(nov2 <= 0 and len(boxes2) == 3 and all(b["l"] >= 0 and b["r"] <= 320.5 and b["sw"] <= b["cw"] + 1 for b in boxes2), "320px 已下线三按钮不溢出且文字完整", (nov2, boxes2))
    check(any(b["t"] == "恢复参赛" for b in boxes2), "320px 已下线详情显示恢复参赛按钮", boxes2)
    check(not nerrs, "320px 新操作布局无 JS 报错", nerrs)
    narrow.close()


def run_ui_settings_test(browser, url):
    print("== H. 设置 / 多语言 / 浅深色 ==")
    ctx = browser.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=2,
                              is_mobile=True, has_touch=True, locale="zh-CN", color_scheme="dark")
    ctx.add_init_script(build_real_mock("豆包奶豆"))
    page = ctx.new_page()
    errs = []
    page.on("pageerror", lambda e: errs.append(str(e)))
    page.goto(url)
    page.wait_for_timeout(750)

    check(page.evaluate("document.documentElement.getAttribute('data-theme')") == "dark", "系统深色时默认跟随为深色")
    check(page.evaluate("window.__MOCK_THEME__") == "system", "启动时向原生同步跟随系统主题模式", page.evaluate("window.__MOCK_THEME__"))
    check(page.locator('#settingsBtn').is_visible(), "顶栏显示设置按钮")
    page.click('#settingsBtn')
    page.wait_for_timeout(200)
    sheet_text = page.locator('#sheet').inner_text()
    check(page.locator('#sheet').get_attribute('data-sheet-kind') == 'settings' and '设置' in sheet_text, "点击设置按钮打开设置面板")
    check(page.locator('#themeOptions .set-opt.active').inner_text() == '跟随系统' and page.locator('#langOptions .set-opt.active').inner_text() == '跟随系统', "默认主题和语言均为跟随系统")
    check(('CarbonBoard v' + APP_VERSION) in sheet_text and '117.72.210.134' in sheet_text and '非官方客户端' in sheet_text, "关于区域显示版本、数据来源与客户端类型")
    check('豆包奶豆' in sheet_text and page.locator('#sheet [data-value="switch-account"]').count() == 1 and page.locator('#sheet [data-value="logout"]').count() == 1, "账号区域显示当前账号与切换/退出入口")
    check('隐私与数据说明' in sheet_text and '恢复默认设置' in sheet_text and page.locator('#sheet [data-value="open-site"]').count() == 1, "设置面板包含隐私说明、官网入口与恢复默认设置")
    page.screenshot(path=os.path.join(SHOTS, "settings_01_dark_zh.png"))

    # 手动浅色
    page.click('#themeOptions [data-value="light"]')
    page.wait_for_timeout(180)
    bg = page.evaluate("getComputedStyle(document.body).backgroundColor")
    rgb = [int(x) for x in bg.replace('rgb(', '').replace(')', '').split(',')[:3]]
    check(page.evaluate("document.documentElement.getAttribute('data-theme')") == "light" and page.locator('#themeOptions .set-opt.active').inner_text() == '浅色', "选择浅色：根节点切到 light 且选中项更新")
    check(sum(rgb) / 3 > 200, "浅色主题页面背景变亮", bg)
    check(page.evaluate("window.__MOCK_THEME__") == "light", "浅色主题同步给原生状态栏")
    page.screenshot(path=os.path.join(SHOTS, "settings_02_light_zh.png"))
    page.evaluate("document.getElementById('sheet').scrollTop = 9999")
    page.wait_for_timeout(100)
    page.screenshot(path=os.path.join(SHOTS, "settings_03_light_bottom_zh.png"))

    # 刷新后保持手动浅色（系统仍是深色）
    stored = page.evaluate("JSON.parse(localStorage.getItem('cl_settings_v1') || '{}')")
    check(stored.get("theme") == "light", "主题选择已持久化到 localStorage", stored)
    page.reload()
    page.wait_for_timeout(750)
    check(page.evaluate("document.documentElement.getAttribute('data-theme')") == "light" and page.evaluate("window.__MOCK_THEME__") == "light", "刷新后仍保持手动浅色并通知原生")

    page.click('#settingsBtn')
    page.wait_for_timeout(180)
    page.click('#themeOptions [data-value="dark"]')
    page.wait_for_timeout(150)
    check(page.evaluate("document.documentElement.getAttribute('data-theme')") == "dark" and page.evaluate("window.__MOCK_THEME__") == "dark", "选择深色立即生效")
    page.click('#themeOptions [data-value="system"]')
    page.wait_for_timeout(150)
    check(page.evaluate("document.documentElement.getAttribute('data-theme')") == "dark" and page.evaluate("window.__MOCK_THEME__") == "system", "切回跟随系统：系统深色时显示深色")
    page.emulate_media(color_scheme="light")
    page.wait_for_timeout(200)
    check(page.evaluate("document.documentElement.getAttribute('data-theme')") == "light", "跟随系统：系统切到浅色后自动变浅")
    page.emulate_media(color_scheme="dark")
    page.wait_for_timeout(200)
    check(page.evaluate("document.documentElement.getAttribute('data-theme')") == "dark", "跟随系统：系统切回深色后自动变深")

    # 切英文
    first_name = page.locator('#list .card .card-name').nth(0).inner_text()
    page.click('#langOptions [data-value="en"]')
    page.wait_for_timeout(250)
    check(page.evaluate("document.documentElement.getAttribute('lang')") == "en" and page.evaluate("document.documentElement.getAttribute('data-lang')") == "en", "切英文：html lang/data-lang 更新为 en")
    check(page.evaluate("document.title") == "CarbonBoard · Carbon League", "切英文：页面标题更新", page.evaluate("document.title"))
    sheet_en = page.locator('#sheet').inner_text()
    check(sheet_en.startswith('Settings') and 'Appearance' in sheet_en and 'Follow System' in sheet_en and 'Language' in sheet_en and 'Account & Data' in sheet_en and 'Reset Settings' in sheet_en, "切英文：设置面板标题、分组与按钮翻译完整", sheet_en[:220])
    check(page.locator('#themeOptions .set-opt.active').inner_text() == 'Follow System' and page.locator('#langOptions .set-opt.active').inner_text() == 'English', "切英文：选中项状态保持正确")
    check(page.locator('.mode-title').inner_text().startswith('My Strategies'), "切英文：主界面模式标题翻译", page.locator('.mode-title').inner_text())
    check(page.locator('#list .card .card-name').nth(0).inner_text() == first_name, "切英文：策略名原文不被误翻译")
    card_en = page.locator('#list .card').nth(0).inner_text()
    check('Placement cap reached' in card_en and 'Overall' in card_en and 'Win rate' in card_en and 'Large Model' not in card_en, "切英文：卡片阶段、三榜与指标翻译（无大模型榜）", card_en[:220])
    cells_en = [" ".join(x.split()) for x in page.locator('#list .card').nth(0).locator('.carbon-rank-strip .mr-rank-cell').all_inner_texts()]
    check(cells_en == ["Overall #1 3674.6", "Light — —", "Speed #1 42.5 ms"], "切英文：Carbon 卡片三榜条翻译（Overall/Light/Speed + 每步不变）", cells_en)
    page.screenshot(path=os.path.join(SHOTS, "settings_04_en_dark.png"))
    page.evaluate("document.getElementById('sheet').scrollTop = 9999")
    page.wait_for_timeout(100)
    page.screenshot(path=os.path.join(SHOTS, "settings_05_en_dark_bottom.png"))
    page.click('#sheet [data-act="close"]')
    page.wait_for_timeout(180)
    page.screenshot(path=os.path.join(SHOTS, "settings_06_home_en_dark.png"))
    check(page.locator('#settingsBtn').get_attribute('aria-label') == 'Settings', "切英文：顶栏按钮无障碍标签翻译", page.locator('#settingsBtn').get_attribute('aria-label'))
    page.click('#list .card >> nth=0')
    page.wait_for_timeout(350)
    en_sheet = page.locator('#sheet').inner_text().replace("\n", " | ")
    en_grid = [" ".join(x.split()) for x in page.locator('#sheet .carbon-board-grid .mr-board-cell').all_inner_texts()]
    check("Board rankings" in en_sheet and "Speed Board | Rank 1 · Avg step 42.5 ms" in en_sheet, "切英文：Carbon 详情极速榜行翻译", en_sheet[:900])
    check(en_grid == ["Overall #1 3674.6", "Lightweight Board — —", "Speed Board #1 Avg step 42.5 ms"], "切英文：Carbon 三榜排名格与每步耗时翻译", en_grid)
    page.screenshot(path=os.path.join(SHOTS, "settings_06b_en_carbon_detail.png"))
    page.click('#sheetBackdrop', position={"x": 20, "y": 20})
    page.wait_for_timeout(150)

    # 英文下打开账号面板
    page.click('#settingsBtn')
    page.wait_for_timeout(180)
    page.click('#sheet [data-value="switch-account"]')
    page.wait_for_timeout(200)
    acct_text = page.locator('#sheet').inner_text()
    check(page.locator('#sheet').get_attribute('data-sheet-kind') == 'account' and 'Account' in acct_text and 'Shared Carbon League account' in acct_text and 'Sign Out' in acct_text and '登录网站账号' not in acct_text, "切英文：账号面板翻译", acct_text[:200])
    page.screenshot(path=os.path.join(SHOTS, "settings_07_account_en.png"))

    # 回到设置：清除缓存保留登录
    page.click('#sheet [data-act="close"]')
    page.wait_for_timeout(150)
    page.click('#settingsBtn')
    page.wait_for_timeout(180)
    cache_before = page.evaluate("Object.keys(localStorage).filter(k => k.indexOf('cl_cache_v3_') === 0).length")
    check(cache_before > 0, "清除缓存前存在本地缓存", cache_before)
    page.click('#sheet [data-value="clear-cache"]')
    page.wait_for_timeout(180)
    cache_after = page.evaluate("Object.keys(localStorage).filter(k => k.indexOf('cl_cache_v3_') === 0).length")
    check(cache_after == 0, "清除本地缓存后缓存键清空", cache_after)
    check(page.evaluate("window.__app.state.user && window.__app.state.user.name") == "豆包奶豆", "清除缓存不会退出登录")
    check(page.locator('#toast').inner_text() == 'Cache cleared. You are still signed in.', "清除缓存英文提示", page.locator('#toast').inner_text())

    # 打开官网
    page.click('#sheet [data-value="open-site"]')
    page.wait_for_timeout(120)
    check(page.evaluate("window.__MOCK_OPEN_URLS__[window.__MOCK_OPEN_URLS__.length - 1]") == "https://117.72.210.134/", "打开官网调用原生 openUrl")

    # 恢复默认设置：主题/语言回到跟随系统 + 清缓存，但保持登录
    page.evaluate("localStorage.setItem('cl_cache_v3_mine', '{}')")
    page.click('#sheet [data-value="reset"]')
    page.wait_for_timeout(300)
    st = page.evaluate("JSON.parse(localStorage.getItem('cl_settings_v1') || '{}')")
    check(st.get("theme") == "system" and st.get("lang") == "system", "恢复默认设置：主题和语言重置为 system", st)
    check(page.evaluate("document.documentElement.getAttribute('data-lang')") == "zh" and page.evaluate("document.documentElement.getAttribute('data-theme')") == "dark", "恢复默认设置：按当前系统（中文/深色）重新应用")
    check('设置' in page.locator('#sheet').inner_text() and '语言、外观与数据' in page.locator('#sheet').inner_text(), "恢复默认设置：设置面板随语言回到中文")
    check(page.evaluate("window.__app.state.user && window.__app.state.user.name") == "豆包奶豆", "恢复默认设置不会退出登录")
    check(page.evaluate("Object.keys(localStorage).filter(k => k.indexOf('cl_cache_v3_') === 0).length") == 0, "恢复默认设置会清除成绩缓存")
    check(page.locator('#toast').inner_text() == '已恢复默认设置', "恢复默认设置提示")
    check(not errs, "设置/多语言/主题测试无 JS 报错", errs)
    ctx.close()

    # 英文系统 + 浅色系统：首次打开即跟随
    ctx2 = browser.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=2,
                               is_mobile=True, has_touch=True, locale="en-US", color_scheme="light")
    ctx2.add_init_script(build_real_mock("豆包奶豆"))
    page2 = ctx2.new_page()
    errs2 = []
    page2.on("pageerror", lambda e: errs2.append(str(e)))
    page2.goto(url)
    page2.wait_for_timeout(750)
    check(page2.evaluate("document.documentElement.getAttribute('data-theme')") == "light" and page2.evaluate("document.documentElement.getAttribute('data-lang')") == "en", "英文系统+浅色系统：首次启动自动跟随")
    check(page2.locator('#settingsBtn').get_attribute('aria-label') == 'Settings', "英文系统：静态按钮 aria-label 翻译")
    check(page2.locator('.mode-title').inner_text().startswith('My Strategies'), "英文系统：主界面英文", page2.locator('.mode-title').inner_text())
    name2 = page2.locator('#list .card .card-name').nth(0).inner_text()
    check(name2 == '.豆神 v2.5 pro', "英文系统：策略名保持原文", name2)
    page2.screenshot(path=os.path.join(SHOTS, "settings_08_home_en_light.png"))
    page2.click('#settingsBtn')
    page2.wait_for_timeout(200)
    page2.screenshot(path=os.path.join(SHOTS, "settings_09_settings_en_light.png"))
    check(page2.locator('#themeOptions .set-opt.active').inner_text() == 'Follow System' and page2.locator('#langOptions .set-opt.active').inner_text() == 'Follow System', "英文系统：设置面板默认选中跟随系统")
    page2.click('#langOptions [data-value="zh"]')
    page2.wait_for_timeout(250)
    check(page2.evaluate("document.documentElement.getAttribute('data-lang')") == "zh" and '设置' in page2.locator('#sheet').inner_text() and page2.locator('.mode-title').inner_text().startswith('我的策略'), "英文系统下手动切回简体中文立即生效")
    page2.click('#themeOptions [data-value="dark"]')
    page2.wait_for_timeout(180)
    check(page2.evaluate("document.documentElement.getAttribute('data-theme')") == "dark" and page2.evaluate("window.__MOCK_THEME__") == "dark", "英文系统下手动切深色生效")
    check(not errs2, "英文系统测试无 JS 报错", errs2)
    ctx2.close()

    # 未登录：设置里可直接去登录
    ctx3 = browser.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=2,
                               is_mobile=True, has_touch=True, locale="zh-CN", color_scheme="light")
    ctx3.add_init_script(build_real_mock(None))
    page3 = ctx3.new_page()
    errs3 = []
    page3.on("pageerror", lambda e: errs3.append(str(e)))
    page3.goto(url)
    page3.wait_for_timeout(700)
    page3.click('#settingsBtn')
    page3.wait_for_timeout(180)
    t3 = page3.locator('#sheet').inner_text()
    check('未登录官网账号' in t3 and page3.locator('#sheet [data-value="login"]').count() == 1, "未登录时设置面板显示登录入口")
    page3.click('#sheet [data-value="login"]')
    page3.wait_for_timeout(200)
    check(page3.locator('#sheet').get_attribute('data-sheet-kind') == 'account' and page3.locator('#loginForm').count() == 1, "设置面板的登录入口打开账号登录面板")
    page3.screenshot(path=os.path.join(SHOTS, "settings_10_loggedout_login.png"))
    check(not errs3, "未登录设置测试无 JS 报错", errs3)
    ctx3.close()

    # 320px 窄屏设置面板
    ctx4 = browser.new_context(viewport={"width": 320, "height": 568}, device_scale_factor=2,
                               is_mobile=True, has_touch=True, locale="zh-CN", color_scheme="dark")
    ctx4.add_init_script(build_real_mock("豆包奶豆"))
    page4 = ctx4.new_page()
    errs4 = []
    page4.on("pageerror", lambda e: errs4.append(str(e)))
    page4.goto(url)
    page4.wait_for_timeout(700)
    page4.click('#settingsBtn')
    page4.wait_for_timeout(200)
    nov = page4.evaluate("Math.max(document.documentElement.scrollWidth, document.body.scrollWidth) - window.innerWidth")
    check(nov <= 0, "320px 设置面板无横向溢出", nov)
    boxes = [page4.locator('#themeOptions .set-opt').nth(i).bounding_box() for i in range(3)]
    check(all(b and b["x"] >= 0 and b["x"] + b["width"] <= 320.5 for b in boxes), "320px 三个主题选项完整位于屏内", boxes)
    page4.screenshot(path=os.path.join(SHOTS, "settings_11_narrow_top.png"))
    page4.evaluate("document.getElementById('sheet').scrollTop = 9999")
    page4.wait_for_timeout(100)
    page4.screenshot(path=os.path.join(SHOTS, "settings_12_narrow_bottom.png"))
    check(not errs4, "320px 设置面板无 JS 报错", errs4)
    ctx4.close()


def run_ui_quota_test(browser, url):
    print("== I. 账号剩余提交额度 ==")
    ctx = browser.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=2,
                              is_mobile=True, has_touch=True, locale="zh-CN", color_scheme="dark")
    ctx.add_init_script(build_real_mock("豆包奶豆"))
    page = ctx.new_page()
    errs = []
    page.on("pageerror", lambda e: errs.append(str(e)))
    page.goto(url)
    page.wait_for_timeout(800)

    qm = page.locator('.quota-main')
    check(qm.is_visible(), "登录后主界面显示今日剩余提交额度")
    check(page.locator('.quota-main .quota-label').inner_text() == '今日剩余提交额度', "主界面额度标题正确", page.locator('.quota-main .quota-label').inner_text())
    check(page.locator('.quota-main .quota-figure b').inner_text() == '10' and page.locator('.quota-main .quota-figure em').inner_text() == '/ 10', "初始剩余额度显示 10 / 10")
    track = page.locator('.quota-main .quota-track')
    check(track.get_attribute('role') == 'progressbar' and track.get_attribute('aria-valuenow') == '10' and track.get_attribute('aria-valuemax') == '10', "额度进度条带完整无障碍数值")
    check(page.locator('.quota-main .quota-track i').evaluate("el => el.style.width") == '100%', "额度充足时进度条为 100%")
    check('low' not in qm.get_attribute('class') and 'empty' not in qm.get_attribute('class'), "初始额度状态为正常色")
    info = page.evaluate("window.__app.quotaInfo()")
    check(info["remaining"] == 10 and info["limit"] == 10 and info["used"] == 0 and info["scope"] == "shared", "quotaInfo 正确读取 shared 额度字段", info)
    page.screenshot(path=os.path.join(SHOTS, "quota_10_main_dark.png"))

    # 刷新同步最新额度（剩余 3 次）
    page.evaluate("window.__MOCK_QUOTA__.remaining=3; window.__MOCK_QUOTA__.used=7; window.__MOCK_QUOTA__.day='2026-12-23'")
    page.click('#refreshBtn')
    page.wait_for_timeout(550)
    check(page.locator('.quota-main .quota-figure b').inner_text() == '3' and page.locator('.quota-main .quota-figure em').inner_text() == '/ 10', "点击刷新后显示最新剩余 3 / 10")
    check(page.evaluate("window.__app.state.session.remaining") == 3 and page.evaluate("window.__app.state.session.used") == 7, "刷新同时更新会话中的 remaining/used")
    check(page.locator('.quota-main .quota-track i').evaluate("el => el.style.width") == '30%' and page.locator('.quota-main .quota-track').get_attribute('aria-valuenow') == '3', "刷新后进度条宽度与 aria 数值同步")
    check('low' not in page.locator('.quota-main').get_attribute('class'), "剩余 3 次仍为正常强调色")

    # 账号弹层里的额度面板
    page.click('#accountBtn')
    page.wait_for_timeout(250)
    panel = page.locator('#sheetContent .quota-panel')
    check(panel.is_visible(), "账号弹层显示额度面板")
    ptext = panel.inner_text()
    check('今日剩余提交额度' in ptext and '3' in ptext and '/ 10' in ptext, "账号弹层显示剩余 3 / 10", ptext.replace('\n', ' '))
    check('三游戏共用 · 今日已用 7 次 · 每天 0 点重置' in ptext, "账号弹层显示共用规则与已用次数", ptext.replace('\n', ' '))
    page.screenshot(path=os.path.join(SHOTS, "quota_11_account_3_dark.png"))

    # 账号弹层刷新按钮同步额度（低额度 2 次）
    page.evaluate("window.__MOCK_QUOTA__.remaining=2; window.__MOCK_QUOTA__.used=8")
    page.click('#sheet [data-act="refresh"]')
    page.wait_for_timeout(600)
    check(page.locator('#sheet').is_hidden(), "账号弹层刷新后自动关闭")
    check(page.locator('.quota-main .quota-figure b').inner_text() == '2' and page.locator('.quota-main .quota-figure em').inner_text() == '/ 10', "账号弹层刷新同步剩余 2 / 10")
    check('low' in page.locator('.quota-main').get_attribute('class'), "剩余 2 次进入低额度提示样式")
    check(page.locator('.quota-main .quota-track i').evaluate("el => el.style.width") == '20%', "低额度进度条为 20%")
    page.screenshot(path=os.path.join(SHOTS, "quota_12_low_dark.png"))

    # 额度用完
    page.click('#accountBtn')
    page.wait_for_timeout(200)
    page.evaluate("window.__MOCK_QUOTA__.remaining=0; window.__MOCK_QUOTA__.used=10")
    page.click('#sheet [data-act="refresh"]')
    page.wait_for_timeout(600)
    check(page.locator('.quota-main .quota-label').inner_text() == '今日提交额度已用完', "额度为 0 时显示已用完提示", page.locator('.quota-main .quota-label').inner_text())
    check(page.locator('.quota-main .quota-figure b').inner_text() == '0' and page.locator('.quota-main .quota-figure em').inner_text() == '/ 10', "额度用完显示 0 / 10")
    check('empty' in page.locator('.quota-main').get_attribute('class'), "额度用完进入 danger 样式")
    check(page.locator('.quota-main .quota-track i').evaluate("el => el.style.width") == '0%' and page.locator('.quota-main .quota-track').get_attribute('aria-valuenow') == '0', "额度用完进度条为 0%")
    page.screenshot(path=os.path.join(SHOTS, "quota_13_empty_dark.png"))
    page.click('#accountBtn')
    page.wait_for_timeout(220)
    ep = page.locator('#sheetContent .quota-panel')
    check('empty' in ep.get_attribute('class') and '今日提交额度已用完' in ep.inner_text() and '今日已用 10 次' in ep.inner_text(), "账号弹层同步显示额度已用完与已用 10 次", ep.inner_text().replace('\n', ' '))
    page.click('#sheetBackdrop', position={"x": 10, "y": 10})
    page.wait_for_timeout(150)

    # 设置页账号区额度
    page.evaluate("window.__MOCK_QUOTA__.remaining=5; window.__MOCK_QUOTA__.used=5")
    page.click('#refreshBtn')
    page.wait_for_timeout(550)
    page.click('#settingsBtn')
    page.wait_for_timeout(250)
    sp = page.locator('.settings-quota .quota-panel')
    check(sp.is_visible() and '今日剩余提交额度' in sp.inner_text() and '5' in sp.inner_text() and '今日已用 5 次' in sp.inner_text(), "设置页面账号区同步显示剩余 5 / 10 与已用 5 次", sp.inner_text().replace('\n', ' '))
    page.screenshot(path=os.path.join(SHOTS, "quota_14_settings_5_dark.png"))

    # 英文模式
    page.click('#langOptions [data-value="en"]')
    page.wait_for_timeout(300)
    check(page.locator('.settings-quota .quota-label').inner_text() == 'Daily submissions left', "英文模式：额度标题翻译", page.locator('.settings-quota .quota-label').inner_text())
    check('Shared across all three games · 5 used today · Resets at 00:00' in page.locator('.settings-quota .quota-meta').inner_text(), "英文模式：额度共用规则与已用次数翻译", page.locator('.settings-quota .quota-meta').inner_text())
    check(page.locator('.settings-quota .quota-track').get_attribute('aria-label') == 'Daily submissions left', "英文模式：进度条 aria-label 翻译")
    page.screenshot(path=os.path.join(SHOTS, "quota_15_settings_en_dark.png"))
    page.click('#sheet [data-act="close"]')
    page.wait_for_timeout(150)
    check(page.locator('.quota-main .quota-label').inner_text() == 'Daily submissions left' and page.locator('.quota-main .quota-figure b').inner_text() == '5', "英文模式：主界面额度条翻译", page.locator('.quota-main').inner_text().replace('\n', ' '))
    page.screenshot(path=os.path.join(SHOTS, "quota_16_main_en_dark.png"))
    page.evaluate("window.__MOCK_QUOTA__.remaining=0; window.__MOCK_QUOTA__.used=10")
    page.click('#refreshBtn')
    page.wait_for_timeout(550)
    check(page.locator('.quota-main .quota-label').inner_text() == 'Daily quota used up' and 'empty' in page.locator('.quota-main').get_attribute('class'), "英文模式：额度用完提示翻译")
    page.screenshot(path=os.path.join(SHOTS, "quota_17_empty_en_dark.png"))

    # 会话缺少额度字段时优雅隐藏，不出现 NaN
    page.evaluate("window.__MOCK_QUOTA__.remaining=null; window.__MOCK_QUOTA__.daily_limit=null; window.__MOCK_QUOTA__.used=null")
    page.click('#refreshBtn')
    page.wait_for_timeout(550)
    check(page.locator('.quota-main').count() == 0, "会话缺少额度字段时隐藏额度条")
    check('NaN' not in page.locator('#contextBar').inner_text(), "缺少额度字段时不显示 NaN")
    check(not errs, "额度功能测试无 JS 报错", errs)
    ctx.close()

    # 未登录时不显示额度
    ctx2 = browser.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=2,
                               is_mobile=True, has_touch=True, locale="zh-CN", color_scheme="light")
    ctx2.add_init_script(build_real_mock(None))
    page2 = ctx2.new_page()
    errs2 = []
    page2.on("pageerror", lambda e: errs2.append(str(e)))
    page2.goto(url)
    page2.wait_for_timeout(700)
    check(page2.locator('.quota-main').count() == 0, "未登录时主界面不显示额度")
    page2.click('#settingsBtn')
    page2.wait_for_timeout(200)
    check(page2.locator('.settings-quota').count() == 0, "未登录时设置页不显示额度")
    page2.click('#sheet [data-value="login"]')
    page2.wait_for_timeout(200)
    check(page2.locator('#sheetContent .quota-panel').count() == 0, "未登录时账号弹层不显示额度")
    check(not errs2, "未登录额度测试无 JS 报错", errs2)
    ctx2.close()

    # 320px 窄屏：中文 + 英文额度条均不溢出
    ctx3 = browser.new_context(viewport={"width": 320, "height": 568}, device_scale_factor=2,
                               is_mobile=True, has_touch=True, locale="zh-CN", color_scheme="dark")
    ctx3.add_init_script(build_real_mock("豆包奶豆"))
    page3 = ctx3.new_page()
    errs3 = []
    page3.on("pageerror", lambda e: errs3.append(str(e)))
    page3.goto(url)
    page3.wait_for_timeout(750)
    nov = page3.evaluate("Math.max(document.documentElement.scrollWidth, document.body.scrollWidth) - window.innerWidth")
    check(nov <= 0, "320px 中文额度条无横向溢出", nov)
    lb = page3.locator('.quota-main .quota-label').bounding_box()
    fb = page3.locator('.quota-main .quota-figure').bounding_box()
    check(lb and fb and lb["x"] >= 0 and fb["x"] + fb["width"] <= 320.5 and lb["x"] + lb["width"] <= fb["x"] + 0.5, "320px 中文额度标题与数字不重叠且位于屏内", (lb, fb))
    page3.screenshot(path=os.path.join(SHOTS, "quota_18_narrow_zh.png"))
    page3.click('#accountBtn')
    page3.wait_for_timeout(220)
    nov_a = page3.evaluate("Math.max(document.documentElement.scrollWidth, document.body.scrollWidth) - window.innerWidth")
    check(nov_a <= 0 and page3.locator('#sheetContent .quota-panel').is_visible(), "320px 账号弹层额度面板不溢出")
    page3.screenshot(path=os.path.join(SHOTS, "quota_19_narrow_account.png"))
    page3.click('#sheetBackdrop', position={"x": 10, "y": 10})
    page3.wait_for_timeout(150)
    page3.click('#settingsBtn')
    page3.wait_for_timeout(220)
    nov_s = page3.evaluate("Math.max(document.documentElement.scrollWidth, document.body.scrollWidth) - window.innerWidth")
    check(nov_s <= 0 and page3.locator('.settings-quota .quota-panel').is_visible(), "320px 设置页额度面板不溢出")
    check(not errs3, "320px 中文额度无 JS 报错", errs3)
    ctx3.close()

    ctx4 = browser.new_context(viewport={"width": 320, "height": 568}, device_scale_factor=2,
                               is_mobile=True, has_touch=True, locale="en-US", color_scheme="light")
    ctx4.add_init_script(build_real_mock("豆包奶豆"))
    page4 = ctx4.new_page()
    errs4 = []
    page4.on("pageerror", lambda e: errs4.append(str(e)))
    page4.goto(url)
    page4.wait_for_timeout(750)
    nov_en = page4.evaluate("Math.max(document.documentElement.scrollWidth, document.body.scrollWidth) - window.innerWidth")
    lb4 = page4.locator('.quota-main .quota-label').bounding_box()
    fb4 = page4.locator('.quota-main .quota-figure').bounding_box()
    check(nov_en <= 0 and lb4 and fb4 and lb4["x"] + lb4["width"] <= fb4["x"] + 0.5, "320px 英文额度标题与数字不重叠且无溢出", (nov_en, lb4, fb4))
    check(page4.locator('.quota-main .quota-label').inner_text() == 'Daily submissions left', "320px 英文系统默认显示英文额度标题")
    page4.screenshot(path=os.path.join(SHOTS, "quota_20_narrow_en_light.png"))
    check(not errs4, "320px 英文额度无 JS 报错", errs4)
    ctx4.close()



def run_ui_tank_ranks_test(browser, url):
    print("== J. 坦克多人局名次统计：分页 / 缓存 / 加载 / 重试 / 英文 ==")
    # 1) 公开榜：真实分页 30 条/页，4 人 133 局=5 页，6 人 376 局=13 页，共 18 次请求
    ctx = browser.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=2, is_mobile=True, has_touch=True, locale="zh-CN")
    ctx.add_init_script(build_real_mock(None))
    page = ctx.new_page()
    errs = []
    page.on("pageerror", lambda e: errs.append(str(e)))
    page.goto(url)
    page.wait_for_timeout(400)
    page.click('[data-welcome-act="public"]')
    page.wait_for_timeout(250)
    page.fill('#publicInput', 'xiaofeiyu_ai')
    page.click('#publicForm button[type="submit"]')
    page.wait_for_timeout(500)
    page.click('.game-tab[data-tab="tanks"]')
    page.wait_for_timeout(350)
    page.click('#list .card >> nth=0')
    page.wait_for_selector('#sheet .tank-rank-slot[data-rank-slot="6"] .rank-dist:not(.loading)', timeout=4000)
    reqs = page.evaluate("window.__MOCK_TANK_HISTORY_REQUESTS__")
    r4 = [r for r in reqs if 'size=4' in r and 'f5c3bf1bafb171c2a190d0ef68f2fca5' in r]
    r6 = [r for r in reqs if 'size=6' in r and 'f5c3bf1bafb171c2a190d0ef68f2fca5' in r]
    check(len(r4) == 5 and len(r6) == 13 and len(reqs) == 18, "名次统计分页请求数：4人 5 页 + 6人 13 页 = 18 次", (len(r4), len(r6), len(reqs)))
    check(all('before=' not in r for r in r4[:1]) and 'before=30' in r4[1] and 'before=120' in r4[-1], "4 人局按 next_before 游标逐页翻页（before=30…120）", r4[:2])
    check('before=360' in r6[-1] and 'before=390' not in r6[-1], "6 人局翻到最后一页即停止（before=360，最后 16 局）", r6[-1])
    check(page.evaluate("!!localStorage.getItem('cl_tank_ranks_v1')"), "名次统计结果写入本机缓存")
    slot6 = page.locator('#sheet .tank-rank-slot[data-rank-slot="6"]').inner_text().replace("\n", " | ")
    check("376 局 · 冠军率 54.0%" in slot6 and "第 6 名 | 25次" in slot6 and "已收录" not in slot6, "376 局全部覆盖：不显示「已收录」部分提示", slot6)
    # 关闭再打开同一策略：命中缓存，不再发请求
    page.click('#sheetBackdrop', position={"x": 20, "y": 20})
    page.wait_for_timeout(150)
    page.evaluate("window.__MOCK_TANK_HISTORY_REQUESTS__ = []")
    page.click('#list .card >> nth=0')
    page.wait_for_timeout(250)
    cached4 = page.locator('#sheet .tank-rank-slot[data-rank-slot="4"]').inner_text().replace("\n", " | ")
    check(page.evaluate("window.__MOCK_TANK_HISTORY_REQUESTS__.length") == 0 and '第 1 名 | 49次' in cached4 and page.locator('#sheet .rank-dist.loading').count() == 0, "再次打开同策略直接命中缓存：0 请求且名次即时显示", cached4)
    page.screenshot(path=os.path.join(SHOTS, "tank_rank_01_public_loaded.png"))
    check(not errs, "公开榜名次统计流程无 JS 报错", errs)
    ctx.close()

    # 2) 英文模式 + 浅色：名次格子与文案完整翻译
    ctx_en = browser.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=2, is_mobile=True, has_touch=True, locale="en-US", color_scheme="light")
    ctx_en.add_init_script(build_real_mock(None))
    pen = ctx_en.new_page()
    errs_en = []
    pen.on("pageerror", lambda e: errs_en.append(str(e)))
    pen.goto(url)
    pen.wait_for_timeout(400)
    pen.click('[data-welcome-act="public"]')
    pen.wait_for_timeout(250)
    pen.fill('#publicInput', 'xiaofeiyu_ai')
    pen.click('#publicForm button[type="submit"]')
    pen.wait_for_timeout(500)
    pen.click('.game-tab[data-tab="tanks"]')
    pen.wait_for_timeout(350)
    pen.click('#list .card >> nth=0')
    pen.wait_for_selector('#sheet .tank-rank-slot[data-rank-slot="6"] .rank-dist:not(.loading)', timeout=4000)
    en4 = pen.locator('#sheet .tank-rank-slot[data-rank-slot="4"]').inner_text().replace("\n", " | ")
    en6 = pen.locator('#sheet .tank-rank-slot[data-rank-slot="6"]').inner_text().replace("\n", " | ")
    check("133 games · 1st-place rate 36.8%" in en4 and "Rank 1 | 49×" in en4 and "Rank 4 | 33×" in en4, "英文模式 4 人局名次文案：games / 1st-place rate / Rank 1 49×", en4)
    check("376 games · 1st-place rate 54.0%" in en6 and "Rank 6 | 25×" in en6, "英文模式 6 人局名次文案翻译完整", en6)
    en_over = pen.evaluate("[...document.querySelectorAll('#sheet .rank-dist')].map(x => x.scrollWidth - x.clientWidth)")
    check(all(x <= 0 for x in en_over), "英文模式名次格子无横向溢出", en_over)
    pen.screenshot(path=os.path.join(SHOTS, "tank_rank_02_en_light.png"))
    check(not errs_en, "英文名次统计流程无 JS 报错", errs_en)
    ctx_en.close()

    # 3) 加载骨架 + 失败重试
    ctx_m = browser.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=2, is_mobile=True, has_touch=True, locale="zh-CN")
    ctx_m.add_init_script(build_real_mock("豆包奶豆"))
    pm = ctx_m.new_page()
    errs_m = []
    pm.on("pageerror", lambda e: errs_m.append(str(e)))
    pm.goto(url)
    pm.wait_for_timeout(650)
    pm.click('.game-tab[data-tab="tanks"]')
    pm.wait_for_timeout(350)
    pm.evaluate("window.__MOCK_TANK_HISTORY_DELAY__ = 180")
    pm.click('#list .card >> nth=0')
    pm.wait_for_timeout(50)
    loading_txt = pm.locator('#sheet .tank-rank-slot[data-rank-slot="4"]').inner_text().replace("\n", " | ")
    check("正在统计名次…" in loading_txt and pm.locator('#sheet .rank-dist.loading').count() == 2, "请求中：4/6 人局先显示「正在统计名次…」与占位格子", loading_txt)
    pm.wait_for_selector('#sheet .tank-rank-slot[data-rank-slot="6"] .rank-dist:not(.loading)', timeout=3000)
    loaded_txt = pm.locator('#sheet .tank-rank-slot[data-rank-slot="4"]').inner_text().replace("\n", " | ")
    check("第 1 名 | 1次" in loaded_txt and "第 3 名 | 1次" in loaded_txt, "加载完成：占位替换为真实名次次数", loaded_txt)
    pm.click('#sheetBackdrop', position={"x": 20, "y": 20})
    pm.wait_for_timeout(150)

    pm.evaluate("window.__MOCK_TANK_HISTORY_DELAY__ = null; window.__MOCK_TANK_HISTORY_FAIL__ = true;")
    pm.click('#list .card >> nth=1')
    pm.wait_for_timeout(200)
    err_txt = pm.locator('#sheet .tank-rank-slot[data-rank-slot="4"]').inner_text().replace("\n", " | ")
    check("名次统计加载失败" in err_txt and pm.locator('#sheet .tank-rank-slot[data-rank-slot="4"] [data-act="retry-tank-ranks"]').count() == 1, "接口失败：显示失败提示与重试按钮", err_txt)
    pm.screenshot(path=os.path.join(SHOTS, "tank_rank_03_error.png"))
    pm.evaluate("window.__MOCK_TANK_HISTORY_FAIL__ = false")
    pm.click('#sheet .tank-rank-slot[data-rank-slot="4"] [data-act="retry-tank-ranks"]')
    pm.wait_for_selector('#sheet .tank-rank-slot[data-rank-slot="4"] .rank-dist:not(.loading)', timeout=3000)
    retry4 = pm.locator('#sheet .tank-rank-slot[data-rank-slot="4"]').inner_text().replace("\n", " | ")
    retry6_err = pm.locator('#sheet .tank-rank-slot[data-rank-slot="6"]').inner_text().replace("\n", " | ")
    check("第 4 名 | 2次" in retry4 and "名次统计加载失败" not in retry4, "点击重试成功：4 人局恢复并显示第 1~4 名次数", retry4)
    check("名次统计加载失败" in retry6_err, "重试仅刷新对应分项，不误伤另一个失败分项", retry6_err)
    pm.click('#sheet .tank-rank-slot[data-rank-slot="6"] [data-act="retry-tank-ranks"]')
    pm.wait_for_selector('#sheet .tank-rank-slot[data-rank-slot="6"] .rank-dist:not(.loading)', timeout=3000)
    retry6 = pm.locator('#sheet .tank-rank-slot[data-rank-slot="6"]').inner_text().replace("\n", " | ")
    check("第 1 名 | 2次" in retry6 and "第 6 名 | 0次" in retry6, "6 人局重试成功：显示全部 6 个名次次数", retry6)
    check(not errs_m, "加载与重试流程无 JS 报错", errs_m)
    ctx_m.close()

def run_ui_carbon_speed_fallback_test(browser, url):
    print("== C2. Carbon 综合/轻量/极速三榜接口失败降级与恢复 ==")
    ctx = browser.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=2, is_mobile=True, has_touch=True, locale="zh-CN")
    ctx.add_init_script(build_real_mock("豆包奶豆"))
    page = ctx.new_page()
    errs = []
    page.on("pageerror", lambda e: errs.append(str(e)))
    page.goto(url)
    page.wait_for_timeout(600)
    check(page.evaluate("window.__app.state.data.carbon[0].speedRank") == 1, "三榜降级前正常显示：综合 #1 / 极速 #1")

    # 1) 极速榜接口 /api/speed-board 503：综合/轻量仍正常，仅极速榜降级为暂不可用
    page.evaluate("window.__MOCK_CARBON_SPEED_FAIL__ = true")
    page.evaluate("() => window.__app.refreshAll()")
    page.wait_for_timeout(220)
    check(page.evaluate("window.__app.state.data.carbon.length") == 3 and page.evaluate("window.__app.state.errors.carbon === null"), "极速榜接口失败：Carbon 3 条策略仍正常加载且无错误")
    check(page.evaluate("window.__app.state.data.carbon[0].speedRank === null && window.__app.state.data.carbon[0].speedAvailable === false && window.__app.state.data.carbon[0].rank === 1 && window.__app.state.data.carbon[1].ranks.light === 1"), "极速榜接口失败：极速名次为空并标记不可用，综合/轻量名次不受影响")
    cells_fail = [" ".join(x.split()) for x in page.locator('#list .card').nth(0).locator('.carbon-rank-strip .mr-rank-cell').all_inner_texts()]
    check(cells_fail == ["综合 #1 3674.6", "轻量 — —", "极速 — —"], "极速榜接口失败：卡片极速榜格显示 — / —", cells_fail)
    page.click('#list .card >> nth=0')
    page.wait_for_timeout(300)
    sheet_fail = page.locator('#sheet').inner_text().replace("\n", " | ")
    grid_fail = [" ".join(x.split()) for x in page.locator('#sheet .carbon-board-grid .mr-board-cell').all_inner_texts()]
    check("计时数据暂不可用" in sheet_fail and grid_fail == ["综合榜 #1 3674.6", "轻量榜 — —", "极速榜 — 计时暂不可用"], "极速榜接口失败：详情显示计时暂不可用而非错误名次", (sheet_fail[:700], grid_fail))
    page.click('#sheetBackdrop', position={"x": 20, "y": 20})
    page.wait_for_timeout(120)

    # 2) 仅决策耗时接口 503：极速榜名次与上榜耗时仍来自 speed-board；未上榜策略失去原始耗时
    page.evaluate("window.__MOCK_CARBON_SPEED_FAIL__ = false; window.__MOCK_CARBON_TIMING_FAIL__ = true;")
    page.evaluate("() => window.__app.refreshAll()")
    page.wait_for_timeout(220)
    tinfo = page.evaluate("({a: [window.__app.state.data.carbon[0].speedRank, window.__app.state.data.carbon[0].speedStepMs], b: [window.__app.state.data.carbon[1].speedRank, window.__app.state.data.carbon[1].speedStepMs]})")
    check(tinfo == {"a": [1, 42.5], "b": [None, None]}, "决策耗时接口失败：上榜策略仍显示极速 #1/42.5ms，未上榜策略不显示耗时", tinfo)
    cells_t = [" ".join(x.split()) for x in page.locator('#list .card').filter(has_text="豆神 v4.2pro").locator('.carbon-rank-strip .mr-rank-cell').all_inner_texts()]
    check(cells_t == ["综合 #4 3371.1", "轻量 #1 3371.1", "极速 — —"], "决策耗时接口失败：未上榜轻量策略卡片极速格为 — / —", cells_t)

    # 3) mine 模式下公开榜 /api/leaderboard 失败：主体仍加载，综合名次留空；极速榜独立接口继续可用
    page.evaluate("window.__MOCK_CARBON_TIMING_FAIL__ = false; window.__MOCK_CARBON_BOARD_FAIL__ = true;")
    page.evaluate("() => window.__app.refreshAll()")
    page.wait_for_timeout(220)
    lobby_fail = page.evaluate("({len: window.__app.state.data.carbon.length, r0: window.__app.state.data.carbon[0].ranks, r1: window.__app.state.data.carbon[1].ranks, s0: window.__app.state.data.carbon[0].speedRank})")
    check(lobby_fail == {"len": 3, "r0": {"all": None, "light": None, "speed": 1}, "r1": {"all": None, "light": 1, "speed": None}, "s0": 1},
          "公开榜失败（mine）：仍保留轻量分榜名次与独立极速榜名次，综合名次不拿分榜位置冒充", lobby_fail)
    cells_b = [" ".join(x.split()) for x in page.locator('#list .card').nth(0).locator('.carbon-rank-strip .mr-rank-cell').all_inner_texts()]
    cells_b1 = [" ".join(x.split()) for x in page.locator('#list .card').filter(has_text="豆神 v4.2pro").locator('.carbon-rank-strip .mr-rank-cell').all_inner_texts()]
    check(cells_b == ["综合 — 3674.6", "轻量 — —", "极速 #1 42.5 ms"] and cells_b1 == ["综合 — 3371.1", "轻量 #1 3371.1", "极速 — 120.5 ms"],
          "公开榜失败（mine）：卡片综合格占位，轻量/极速仍正确", (cells_b, cells_b1))

    # 4) 接口恢复后刷新恢复三榜名次
    page.evaluate("window.__MOCK_CARBON_BOARD_FAIL__ = false")
    page.evaluate("() => window.__app.refreshAll()")
    page.wait_for_timeout(220)
    rec = page.evaluate("({len: window.__app.state.data.carbon.length, rank: window.__app.state.data.carbon[1].rank, ranks: window.__app.state.data.carbon[1].ranks, speedRank: window.__app.state.data.carbon[0].speedRank, step: window.__app.state.data.carbon[0].speedStepMs})")
    check(rec == {"len": 3, "rank": 4, "ranks": {"all": 4, "light": 1, "speed": None}, "speedRank": 1, "step": 42.5}, "接口恢复后刷新：综合 #4 / 轻量 #1 / 极速 #1 与 42.5 ms 恢复", rec)
    cells_rec = [" ".join(x.split()) for x in page.locator('#list .card').nth(0).locator('.carbon-rank-strip .mr-rank-cell').all_inner_texts()]
    check(cells_rec == ["综合 #1 3674.6", "轻量 — —", "极速 #1 42.5 ms"], "接口恢复后卡片三榜格恢复", cells_rec)
    check(not errs, "三榜降级与恢复流程无 JS 报错", errs)
    ctx.close()


def run_ui_career_test(browser, url):
    print("== K. UI 集成：个人主页 / 作者主页（三游戏） ==")
    ctx = browser.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=2, locale="zh-CN")
    ctx.add_init_script(build_real_mock("豆包奶豆"))
    page = ctx.new_page()
    errs = []
    page.on("pageerror", lambda e: errs.append(str(e)))
    page.goto(url)
    page.wait_for_timeout(650)

    helper = page.evaluate("({gp: window.__app.careerGameParam('mr'), m: window.__app.careerMonday(1798306236)})")
    check(helper == {"gp": "microrts", "m": 1797782400}, "个人主页逻辑：mr 映射 microrts，周一起点按北京时间", helper)
    check(page.locator('#contextBar [data-ctx="career"]').inner_text().strip() == "主页", "我的策略顶部显示个人主页入口")

    # 1) 自己的个人主页：完整渲染
    page.evaluate("window.__MOCK_CAREER_MORE_HONORS__ = true")
    page.click('#contextBar [data-ctx="career"]')
    page.wait_for_timeout(360)
    check(page.locator('#sheet').get_attribute('data-sheet-kind') == 'career', "点击主页打开个人主页弹层")
    check(page.evaluate("window.__MOCK_CAREER_REQUESTS__").count('/api/me/career/carbon') == 1, "个人主页请求 /api/me/career/carbon")
    check(page.evaluate("window.__MOCK_CAREER_REQUESTS__.filter(function(p){return p.indexOf('/api/career/')===0}).length") == 0, "个人主页不误请求公开作者接口")
    page.screenshot(path=os.path.join(SHOTS, "career_01_mine_390.png"))

    metric_vals = [" ".join(x.split()) for x in page.locator('.cr-metrics > div').all_inner_texts()]
    check(len(metric_vals) == 4 and metric_vals[0].startswith("当前展示分 3637.2") and "3667.6" in metric_vals[1] and "#4" in metric_vals[2] and "99.1%" in metric_vals[3],
          "个人主页四项指标：当前展示分/历史最高分/综合排名/超越玩家", metric_vals)
    head = " ".join(page.locator('.cr-head').inner_text().split())
    check("豆包奶豆" in head and "王者" in head and "★★★★★" in head and "定段超越 99.0%" in head, "个人主页头部：用户名、王者五星与定段信息", head)
    check(page.locator('.cr-actions [data-act="career-self"]').count() == 0 and page.locator('.cr-actions [data-act="web"]').get_attribute('data-web') == '/carbon/#player',
          "自己主页：不显示我的主页按钮，官网入口指向 #player")
    check(page.locator('.cr-plot svg').count() == 1 and page.locator('.cr-plot .cr-line').count() >= 1 and page.locator('.cr-plot .cr-spot').count() >= 5,
          "成长曲线：存在 SVG 折线与采样点")
    check(page.locator('.cr-trend [data-career-act="by"][data-value="version"]').count() == 1, "自己主页：提供按版本切换")
    check("34" in page.locator('.cr-record').inner_text() and page.locator('.cr-strip i').count() == 20, "连胜纪录：34 连胜与近 20 局胜负条", page.locator('.cr-record').inner_text())
    week_txt = " ".join(page.locator('.cr-week').inner_text().split())
    check(all(t in week_txt for t in ["每周战报", "计分对局", "759", "#6 → #4", "3311.5 → 3637.2", "战报怎么算？"]),
          "每周战报：对局/胜率/名次变化/分数变化", week_txt[:360])
    goals_txt = page.locator('.cr-goals').inner_text().replace("\n", " ")
    check(all(t in goals_txt for t in ["超越自己", "还差 30.4 分", "还差 3 名", "还差 0.9 个百分点"]), "超越自己：三项差距", goals_txt)
    check(page.locator('.cr-gem').count() == 6 and "14 / 17" in page.locator('.cr-wall .cr-heading').inner_text(), "成就馆：默认展示前 6 项与 14/17 计数")
    check(page.locator('.cr-honor').count() == 4 and page.locator('.cr-honors-toggle').count() == 1, "荣誉墙：超过 4 期默认收起显示 4 期并给出展开按钮")
    hon_txt = " ".join(page.locator('.cr-honors').inner_text().split())
    check(all(t in hon_txt for t in ["上榜 5 期", "最佳名次 #1", "77 份上榜记录"]), "荣誉墙：周期/最佳名次/上榜记录统计", hon_txt[:220])
    check(page.locator('.cr-news li').count() >= 3 and page.locator('.cr-log-row').count() == 5, "最近突破与近期提交（前 5 条）展示")
    check("按版本查看时" in page.locator('.cr-rules').text_content(), "自己主页规则说明包含按版本说明")
    foot = " ".join(page.locator('.cr-time').inner_text().split())
    check("北京时间" in foot and "按版本记录和近期提交仅自己可见" in foot, "自己主页页脚标注可见范围", foot)

    # 2) 成长曲线交互
    page.click('[data-career-act="range"][data-value="30"]')
    page.wait_for_timeout(120)
    check(page.locator('[data-career-act="range"][data-value="30"]').get_attribute('aria-pressed') == 'true', "成长曲线：切换到 30 天")
    page.click('[data-career-act="metric"][data-value="rank"]')
    page.wait_for_timeout(120)
    rd = " ".join(page.locator('.cr-readout').inner_text().split())
    check(page.locator('[data-career-act="metric"][data-value="rank"]').get_attribute('aria-pressed') == 'true' and rd.startswith('#4') and '12/27' in rd,
          "成长曲线：切到综合排名并显示最新读数", rd)
    page.click('[data-career-act="metric"][data-value="ahead"]')
    page.wait_for_timeout(120)
    check('%' in page.locator('.cr-readout').inner_text(), "成长曲线：切到超越比例读数")
    page.click('[data-career-act="by"][data-value="version"]')
    page.wait_for_timeout(120)
    rd_v = " ".join(page.locator('.cr-readout').inner_text().split())
    check(page.locator('[data-career-act="by"][data-value="version"]').get_attribute('aria-pressed') == 'true'
          and page.locator('[data-career-act="metric"][data-value="ahead"]').count() == 0
          and page.locator('[data-career-act="metric"][data-value="score"]').get_attribute('aria-pressed') == 'true'
          and 'v6' in rd_v and '提交' in rd_v,
          "成长曲线：按版本模式隐藏超越比例、自动切回最高分并显示版本读数", rd_v)
    page.click('[data-career-act="range"][data-value="0"]')
    page.wait_for_timeout(120)
    cap = page.locator('.cr-caption').inner_text().replace("\n", " ")
    check("6 个版本" in cap, "成长曲线：按版本 + 全部显示 6 个版本", cap)
    check(page.locator('.cr-plot .cr-spot').count() == 6, "成长曲线：按版本绘制 6 个版本点")
    page.click('[data-career-act="by"][data-value="day"]')
    page.wait_for_timeout(120)

    # 3) 每周战报导航
    w0 = " ".join(page.locator('.cr-week-stats').inner_text().split())
    page.click('[data-career-act="week-prev"]')
    page.wait_for_timeout(120)
    w1 = " ".join(page.locator('.cr-week-stats').inner_text().split())
    check(w0 != w1 and page.locator('[data-career-act="week-next"]').is_enabled(), "每周战报：前一周按钮切换周数据", (w0[:100], w1[:100]))
    page.select_option('[data-career-week-select]', index=0)
    page.wait_for_timeout(120)
    w2 = " ".join(page.locator('.cr-week-stats').inner_text().split())
    check(w2 == w0 and page.locator('[data-career-act="week-next"]').is_disabled(), "每周战报：下拉选择本周恢复并禁用后一周", w2[:100])

    # 4) 成就筛选/展开、荣誉展开与详情
    page.click('[data-career-act="awards"][data-value="earned"]')
    page.wait_for_timeout(100)
    check(page.locator('.cr-gem').count() == 14 and page.locator('.cr-expand-wall').count() == 0, "成就馆：已获得筛选显示 14 项且隐藏展开按钮")
    page.click('[data-career-act="awards"][data-value="locked"]')
    page.wait_for_timeout(100)
    check(page.locator('.cr-gem').count() == 3, "成就馆：待解锁筛选显示 3 项")
    page.click('[data-career-act="awards"][data-value="all"]')
    page.wait_for_timeout(100)
    check(page.locator('.cr-gem').count() == 6, "成就馆：切回全部恢复默认折叠 6 项")
    page.click('[data-career-act="awards-toggle"]')
    page.wait_for_timeout(100)
    check(page.locator('.cr-gem').count() == 17 and "收起" in page.locator('.cr-expand-wall').inner_text(), "成就馆：展开显示全部 17 项")
    page.locator('.cr-honor summary').first.click()
    page.wait_for_timeout(100)
    check(page.locator('.cr-honor').first.get_attribute('open') is not None and page.locator('.cr-honor').first.locator('ol li').count() >= 1,
          "荣誉墙：点击奖牌卡可展开该期全部名次")
    page.click('.cr-honors-toggle')
    page.wait_for_timeout(100)
    check(page.locator('.cr-honor').count() == 5 and "收起往期" in page.locator('.cr-honors-toggle').inner_text(), "荣誉墙：展开往期显示 5 期")
    page.click('.cr-honors-toggle')
    page.wait_for_timeout(100)
    check(page.locator('.cr-honor').count() == 4, "荣誉墙：收起往期恢复 4 期")
    page.evaluate("window.__handleBack()")
    page.wait_for_timeout(150)

    # 5) 策略详情 → 公开作者主页 → 我的主页 → 返回策略
    page.locator('#list .card').filter(has_text="豆神 v4.2pro").first.click()
    page.wait_for_timeout(350)
    check(page.locator('#sheet [data-act="career"]').count() == 1 and page.locator('#sheet .manage-row [data-act="career"]').count() == 0,
          "策略详情显示查看作者主页按钮，且不混入管理按钮行")
    page.click('#sheet [data-act="career"]')
    page.wait_for_timeout(360)
    reqs = page.evaluate("window.__MOCK_CAREER_REQUESTS__")
    check(page.locator('#sheet').get_attribute('data-sheet-kind') == 'career' and reqs[-1] == '/api/career/carbon/5d2b4e01d773631f0cf494b28fc058fc',
          "详情进入公开作者主页：请求 /api/career/carbon/<id>", reqs[-1])
    pub_txt = " ".join(page.locator('#sheet').inner_text().split())
    check("作者主页" in pub_txt and "豆包奶豆" in pub_txt and "← 返回策略" in pub_txt and "我的主页" in pub_txt,
          "公开作者主页：标题/作者/返回策略/我的主页按钮", pub_txt[:260])
    check(page.locator('.cr-log-row').count() == 0 and page.locator('[data-career-act="by"]').count() == 0,
          "公开作者主页隐藏近期提交与按版本切换")
    check("按版本查看时" not in page.locator('.cr-rules').text_content(), "公开作者主页规则说明不含按版本说明")
    pub_foot = " ".join(page.locator('.cr-time').inner_text().split())
    check("公开主页" in pub_foot, "公开作者主页页脚标注公开主页", pub_foot)
    page.screenshot(path=os.path.join(SHOTS, "career_02_public_390.png"))
    page.click('#sheet [data-act="career-self"]')
    page.wait_for_timeout(360)
    self_after_pub = page.evaluate("window.__MOCK_CAREER_REQUESTS__")
    check(page.locator('[data-act="career-self"]').count() == 0 and page.locator('.cr-log-row').count() == 5
          and self_after_pub[-1] == '/api/me/career/carbon' and page.locator('[data-act="career-back"]').count() == 1,
          "公开主页点我的主页：切到自页、保留返回策略入口并显示近期提交")
    page.click('#sheet [data-act="career-back"]')
    page.wait_for_timeout(350)
    check(page.locator('#sheet').get_attribute('data-sheet-kind') == 'detail' and "豆神 v4.2pro" in page.locator('#sheet').inner_text(),
          "作者主页点返回策略：回到原策略详情")

    # 6) 作者主页 404 / 500 与重试
    page.evaluate("window.__MOCK_CAREER_FAIL__ = 404")
    page.click('#sheet [data-act="career"]')
    page.wait_for_timeout(350)
    err404 = " ".join(page.locator('#sheet').inner_text().split())
    check("暂时无法查看作者主页" in err404 and "新入榜的作者会在下一轮更新后显示" in err404 and page.locator('#sheet [data-act="career-back"]').count() == 1,
          "作者主页 404：显示专门提示与返回策略按钮", err404[:260])
    page.click('#sheet [data-act="career-back"]')
    page.wait_for_timeout(250)
    page.evaluate("window.__MOCK_CAREER_FAIL__ = 500")
    page.click('#sheet [data-act="career"]')
    page.wait_for_timeout(350)
    err500 = " ".join(page.locator('#sheet').inner_text().split())
    check("暂时无法加载主页" in err500 and page.locator('#sheet [data-act="career-retry"]').count() == 1,
          "作者主页 500：显示加载失败与重试按钮", err500[:220])
    page.evaluate("window.__MOCK_CAREER_FAIL__ = 0")
    page.click('#sheet [data-act="career-retry"]')
    page.wait_for_timeout(360)
    check(page.locator('.cr-metrics').count() == 1 and "作者主页" in page.locator('#sheet').inner_text(),
          "作者主页失败后点重试恢复加载")
    page.evaluate("window.__handleBack()")
    page.wait_for_timeout(150)

    # 7) 内置/复刻策略不显示作者主页按钮
    page.evaluate("""() => {
      var src = window.__app.state.data.carbon[0];
      var a = Object.assign({}, src, {id:'test-builtin-career', name:'内置策略测试', builtin:true, author:'官方', editable:false});
      var b = Object.assign({}, src, {id:'test-origin-career', name:'复刻策略测试', builtin:false, origin:'abc', editable:false});
      window.__app.state.data.carbon.push(a, b);
      window.__app.openDetail('carbon', 'test-builtin-career');
    }""")
    page.wait_for_timeout(280)
    check(page.locator('#sheet [data-act="career"]').count() == 0, "内置策略详情不显示查看作者主页按钮")
    page.evaluate("window.__app.openDetail('carbon', 'test-origin-career')")
    page.wait_for_timeout(280)
    check(page.locator('#sheet [data-act="career"]').count() == 0, "复刻策略详情不显示查看作者主页按钮")
    page.evaluate("window.__handleBack()")
    page.wait_for_timeout(150)

    # 8) 三个游戏：自页接口映射 & 公开作者主页
    page.click('.game-tab[data-tab="mr"]')
    page.wait_for_timeout(420)
    page.click('#contextBar [data-ctx="career"]')
    page.wait_for_timeout(380)
    mr_reqs = page.evaluate("window.__MOCK_CAREER_REQUESTS__")
    mr_txt = " ".join(page.locator('#sheet').inner_text().split())
    check(mr_reqs[-1] == '/api/me/career/microrts' and "microRTS" in mr_txt and "个人主页" in mr_txt and page.locator('.cr-metrics').count() == 1,
          "microRTS 个人主页：自页请求 /api/me/career/microrts", (mr_reqs[-1], mr_txt[:140]))
    page.evaluate("window.__handleBack()")
    page.wait_for_timeout(120)
    page.locator('#list .card').filter(has_text="小肥鱼v791").first.click()
    page.wait_for_timeout(350)
    page.click('#sheet [data-act="career"]')
    page.wait_for_timeout(380)
    mr_reqs2 = page.evaluate("window.__MOCK_CAREER_REQUESTS__")
    mr_pub = " ".join(page.locator('#sheet').inner_text().split())
    check(mr_reqs2[-1] == '/api/career/microrts/402bff94acc1001cf7b476789ce7b86e' and "作者主页" in mr_pub and "cjc_de_ds" in mr_pub,
          "microRTS 作者主页：公开接口把 mr 映射为 microrts", (mr_reqs2[-1], mr_pub[:140]))
    page.evaluate("window.__handleBack()")
    page.wait_for_timeout(120)

    page.click('.game-tab[data-tab="tanks"]')
    page.wait_for_timeout(420)
    page.click('#contextBar [data-ctx="career"]')
    page.wait_for_timeout(380)
    tk_reqs = page.evaluate("window.__MOCK_CAREER_REQUESTS__")
    tk_txt = " ".join(page.locator('#sheet').inner_text().split())
    check(tk_reqs[-1] == '/api/me/career/tanks' and "坦克混战" in tk_txt and "个人主页" in tk_txt
          and page.locator('.cr-form [data-career-act="streak"]').count() == 3 and "冠军率" in tk_txt,
          "坦克个人主页：自页接口与 2/4/6 人连胜切换入口", (tk_reqs[-1], tk_txt[:180]))
    page.click('.cr-form [data-career-act="streak"][data-track="4"]')
    page.wait_for_timeout(120)
    check(page.locator('.cr-form [data-career-act="streak"][data-track="4"]').get_attribute('aria-pressed') == 'true'
          and "4 人" in page.locator('.cr-form').inner_text().replace("\n", " "),
          "坦克连胜纪录：切换到 4 人连冠")
    page.screenshot(path=os.path.join(SHOTS, "career_04_tanks_390.png"))
    page.evaluate("window.__handleBack()")
    page.wait_for_timeout(120)
    page.locator('#list .card').filter(has_text="XFY-6PJ05").first.click()
    page.wait_for_timeout(350)
    page.click('#sheet [data-act="career"]')
    page.wait_for_timeout(380)
    tk_reqs2 = page.evaluate("window.__MOCK_CAREER_REQUESTS__")
    tk_pub = " ".join(page.locator('#sheet').inner_text().split())
    check(tk_reqs2[-1] == '/api/career/tanks/efdbd43539d0e87d873ebca2d709b0d8' and "作者主页" in tk_pub and "BabyModel" in tk_pub,
          "坦克作者主页：公开接口 /api/career/tanks/<id>", (tk_reqs2[-1], tk_pub[:140]))
    page.evaluate("window.__handleBack()")
    page.wait_for_timeout(150)

    # 9) 账号弹层入口
    page.click('#accountBtn')
    page.wait_for_timeout(200)
    check(page.locator('#sheet [data-act="career-self"]').count() == 1 and "个人主页" in page.locator('#sheet [data-act="career-self"]').inner_text(),
          "已登录账号弹层显示个人主页入口")
    page.click('#sheet [data-act="career-self"]')
    page.wait_for_timeout(380)
    check(page.locator('#sheet').get_attribute('data-sheet-kind') == 'career' and "个人主页" in page.locator('#sheet').inner_text(),
          "账号弹层点个人主页打开当前游戏个人主页")
    page.evaluate("window.__handleBack()")
    page.wait_for_timeout(150)
    check(not errs, "个人主页主流程无 JS 报错", errs)
    ctx.close()

    # 10) 未登录打开自己的主页：401 登录引导
    ctx2 = browser.new_context(viewport={"width": 390, "height": 844}, locale="zh-CN")
    ctx2.add_init_script(build_real_mock(None))
    page2 = ctx2.new_page()
    errs2 = []
    page2.on("pageerror", lambda e: errs2.append(str(e)))
    page2.goto(url)
    page2.wait_for_timeout(550)
    page2.evaluate("window.__app.openCareerSheet('carbon', null, {fromDetail:null})")
    page2.wait_for_timeout(360)
    t401 = " ".join(page2.locator('#sheet').inner_text().split())
    check("登录后查看自己的主页" in t401 and page2.locator('[data-act="career-login"]').count() == 1,
          "未登录个人主页：401 显示登录引导而非报错弹窗", t401[:200])
    page2.click('#sheet [data-act="career-login"]')
    page2.wait_for_timeout(200)
    check(page2.locator('#sheet').get_attribute('data-sheet-kind') == 'account' and page2.locator('#loginForm').count() == 1,
          "个人主页登录引导：点登录/注册进入登录表单")
    check(not errs2, "未登录个人主页流程无 JS 报错", errs2)
    ctx2.close()

    # 11) 英文 + 320px 个人主页
    ctx3 = browser.new_context(viewport={"width": 320, "height": 690}, locale="zh-CN")
    ctx3.add_init_script(build_real_mock("豆包奶豆"))
    page3 = ctx3.new_page()
    errs3 = []
    page3.on("pageerror", lambda e: errs3.append(str(e)))
    page3.goto(url)
    page3.wait_for_timeout(600)
    page3.click('#settingsBtn')
    page3.wait_for_timeout(120)
    page3.click('#langOptions [data-value="en"]')
    page3.wait_for_timeout(120)
    page3.click('#sheet [data-act="close"]')
    page3.click('#contextBar [data-ctx="career"]')
    page3.wait_for_timeout(380)
    en_txt = " ".join(page3.locator('#sheet').inner_text().split())
    need_en = ["My Profile", "Growth Curve", "Win Streak Record", "Weekly Report", "Beat Your Best",
               "Achievement Hall", "Honor Wall", "Recent Breakthroughs", "Recent Submissions",
               "Current display score", "Official scored games", "King"]
    check(all(t in en_txt for t in need_en), "英文模式：个人主页主要区块与指标翻译", [t for t in need_en if t not in en_txt])
    not_zh = ["我的成长记录", "在榜策略", "下一目标", "定段最高分策略近况", "显示分变化"]
    check(all(t not in en_txt for t in not_zh), "英文模式：个人主页动态标签不残留中文", [t for t in not_zh if t in en_txt])
    over = page3.evaluate("Math.max(document.documentElement.scrollWidth, document.body.scrollWidth) - window.innerWidth")
    sheet_over = page3.evaluate("document.querySelectorAll('.cr-card, .cr-head, .cr-metrics').length && Math.max.apply(null, [...document.querySelectorAll('.cr-wrap, .cr-card, .cr-head, .cr-metrics, .cr-gem, .cr-honor')].map(x => x.scrollWidth - x.clientWidth))")
    check(over <= 0 and sheet_over <= 1, "320px 英文个人主页无横向溢出", (over, sheet_over))
    page3.screenshot(path=os.path.join(SHOTS, "career_03_mine_en_320.png"))
    page3.click('[data-career-act="by"][data-value="version"]')
    page3.wait_for_timeout(120)
    check(page3.locator('[data-career-act="metric"][data-value="score"]').inner_text() == "Best score"
          and page3.locator('[data-career-act="metric"][data-value="ahead"]').count() == 0,
          "英文模式：按版本切换后指标按钮翻译正确")
    check(not errs3, "英文 320px 个人主页无 JS 报错", errs3)
    ctx3.close()


def run_ui_updates_test(browser, url):
    print("== L. 官网更新同步与体验优化：繁体中文 / 搜索 / 双周榜 / 平均耗时 / 回到顶部 ==")
    ctx = browser.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=2, locale="zh-CN")
    ctx.add_init_script(build_real_mock("豆包奶豆"))
    page = ctx.new_page()
    errs = []
    page.on("pageerror", lambda e: errs.append(str(e)))
    page.goto(url)
    page.wait_for_timeout(700)

    # ---- 纯逻辑 ----
    logic = page.evaluate("""() => ({
      tags: ['zh-TW','zh-Hant','zh-Hant-TW','zh-HK','zh-MO','zh-CN','zh-SG','zh','en-US','en'].map(t => [t, window.__app.langFromTag(t)]),
      fmt: [0.005, 14.062, 999.9, 1000, 2115].map(v => window.__app.fmtDurationMs(v)),
      none: [window.__app.fmtDurationMs(null), window.__app.fmtDurationMs(-1)],
      fp: [
        window.__app.fortnightBoardPath('carbon', 'heavy', '2026-12-14'),
        window.__app.fortnightBoardPath('carbon', 'light', '2026-12-14'),
        window.__app.fortnightBoardPath('mr', null, '2026-12-14'),
        window.__app.fortnightBoardPath('tanks', null, '2026-12-14')
      ],
      dp: [window.__app.decisionTimePath('carbon'), window.__app.decisionTimePath('mr'), window.__app.decisionTimePath('tanks')]
    })""")
    tag_map = dict(logic["tags"])
    check(tag_map["zh-TW"] == "zh-Hant" and tag_map["zh-Hant"] == "zh-Hant" and tag_map["zh-Hant-TW"] == "zh-Hant"
          and tag_map["zh-HK"] == "zh-Hant" and tag_map["zh-MO"] == "zh-Hant" and tag_map["zh-CN"] == "zh"
          and tag_map["zh-SG"] == "zh" and tag_map["zh"] == "zh" and tag_map["en-US"] == "en", "语言识别：繁体地区识别为 zh-Hant", logic["tags"])
    check(logic["fmt"] == ["小于 0.01 毫秒", "14.1 毫秒", "999.9 毫秒", "1.00 秒", "2.12 秒"] and logic["none"] == ["—", "—"],
          "平均耗时格式化：毫秒/秒/小于 0.01 毫秒", (logic["fmt"], logic["none"]))
    check(logic["fp"] == [
        "/api/ui/fortnight/carbon/heavy/2026-12-14.json",
        "/api/ui/fortnight/carbon/light/2026-12-14.json",
        "/api/ui/fortnight/microrts/2026-12-14.json",
        "/api/ui/fortnight/tanks/2026-12-14.json?score=p50-p95-v1"
    ], "双周榜接口路径：捕碳分组、microRTS 参数、坦克新版综合分查询", logic["fp"])
    check(logic["dp"] == ["/api/ui/decision-times/carbon.json", "/api/ui/decision-times/microrts.json", "/api/ui/decision-times/tanks.json"],
          "平均耗时接口路径映射", logic["dp"])

    # ---- 中文列表搜索 ----
    check(page.locator('#listTitle').inner_text() == "我的策略" and page.locator('#fortnightBtn').inner_text() == "双周榜",
          "列表标题与双周榜入口按钮显示")
    check(page.locator('#listQuery').get_attribute('placeholder') == "搜索策略或作者" and page.locator('#listSearch').is_visible() and page.locator('#listQueryClear').is_hidden(),
          "列表搜索框默认显示、清除按钮默认隐藏")
    page.fill('#listQuery', 'v4.2')
    page.wait_for_timeout(150)
    check(page.locator('#list .card').count() == 1 and '豆神 v4.2pro' in page.locator('#list').inner_text(), "列表搜索：按策略名过滤")
    meta = page.locator('#listMeta').inner_text()
    check(meta.startswith('显示 1 / 共 3 份') and '更新于' in meta and page.locator('#listQueryClear').is_visible(), "列表搜索：显示匹配数量与清除按钮", meta)
    page.fill('#listQuery', 'V4.2PRO')
    page.wait_for_timeout(120)
    check(page.locator('#list .card').count() == 1, "列表搜索：大小写不敏感")
    page.fill('#listQuery', '豆包奶豆')
    page.wait_for_timeout(120)
    check(page.locator('#list .card').count() == 2 and page.locator('#listMeta').inner_text().startswith('显示 2 / 共 3 份'), "列表搜索：按作者过滤")
    page.fill('#listQuery', 'cthulhu')
    page.wait_for_timeout(120)
    check(page.locator('#list .card').count() == 1 and 'Daoloth' in page.locator('#list').inner_text(), "列表搜索：作者大小写不敏感")
    page.fill('#listQuery', '不存在的策略xyz')
    page.wait_for_timeout(150)
    empty_text = " ".join(page.locator('#list').inner_text().split())
    check(page.locator('#list .card').count() == 0 and "没有找到匹配的策略" in empty_text and "不存在的策略xyz" in empty_text and "清除搜索" in empty_text,
          "列表搜索：无结果给出说明与清除入口", empty_text[:160])
    page.click('#list [data-state-act="clear-query"]')
    page.wait_for_timeout(150)
    check(page.locator('#list .card').count() == 3 and page.input_value('#listQuery') == '' and page.locator('#listQueryClear').is_hidden()
          and page.locator('#listMeta').inner_text().startswith('共 3 份'), "列表搜索：空结果点清除搜索恢复全部")
    page.fill('#listQuery', 'v2.5')
    page.wait_for_timeout(120)
    page.click('#listQueryClear')
    page.wait_for_timeout(150)
    check(page.locator('#list .card').count() == 3 and page.input_value('#listQuery') == '' and page.locator('#listQueryClear').is_hidden(),
          "列表搜索：点清除按钮恢复全部并隐藏清除按钮")
    page.fill('#listQuery', 'v4.2')
    page.wait_for_timeout(120)
    page.click('.game-tab[data-tab="mr"]')
    page.wait_for_timeout(500)
    check(page.input_value('#listQuery') == '' and page.locator('#listMeta').inner_text().startswith('共 6 份') and page.locator('#list .card').count() == 6,
          "切换游戏时自动清空搜索词，避免筛选串游戏")

    # ---- 回到顶部 ----
    page.evaluate("window.scrollTo(0, document.body.scrollHeight)")
    page.wait_for_timeout(280)
    check(page.evaluate("window.scrollY") > 480 and "show" in (page.locator('#toTop').get_attribute('class') or ''), "长列表下滑后显示回到顶部悬浮按钮")
    dt_base = page.evaluate("window.__MOCK_DECISION_REQUESTS__.length")
    page.locator('#list .card').filter(has_text='小肥鱼v791').first.click()
    page.wait_for_timeout(280)
    page.wait_for_function("(() => { const n = document.querySelector('[data-detail-timing=\"game\"]'); return n && n.textContent.trim() !== '—'; })()", timeout=5000)
    check(page.locator('#toTop').evaluate("el => el.classList.contains('show')") is False and page.locator('body.sheet-open').count() == 1,
          "打开弹层时隐藏回到顶部按钮")
    # ---- 平均耗时（microRTS / 坦克 / 捕碳） ----
    labels = page.locator('.meta-row .k').all_inner_texts()
    vals = [x.strip() for x in page.locator('[data-detail-timing]').all_inner_texts()]
    check('平均每局耗时' in labels and '平均每步耗时' in labels and vals == ['20.38 秒', '8.8 毫秒'],
          "microRTS 策略详情显示平均每局/每步耗时", vals)
    reqs_dt = page.evaluate("window.__MOCK_DECISION_REQUESTS__")
    check(reqs_dt[dt_base:] == ['/api/ui/decision-times/microrts.json'] and reqs_dt.count('/api/ui/decision-times/microrts.json') == 1,
          "microRTS 耗时接口只请求一次", reqs_dt)
    page.evaluate("window.__handleBack()")
    page.wait_for_timeout(150)
    page.evaluate("window.scrollTo(0, document.body.scrollHeight)")
    page.wait_for_timeout(280)
    check("show" in (page.locator('#toTop').get_attribute('class') or ''), "关闭弹层后回到顶部按钮按滚动位置恢复")
    page.locator('#toTop').click()
    page.wait_for_function("window.scrollY < 5", timeout=3000)
    page.wait_for_timeout(120)
    check("show" not in (page.locator('#toTop').get_attribute('class') or ''), "点击回到顶部后滚回页面顶部并隐藏按钮")
    page.locator('#list .card').filter(has_text='小肥鱼v786').first.click()
    page.wait_for_timeout(280)
    page.wait_for_function("(() => { const n = document.querySelector('[data-detail-timing=\"game\"]'); return n && n.textContent.trim() !== '—'; })()", timeout=5000)
    vals2 = [x.strip() for x in page.locator('[data-detail-timing]').all_inner_texts()]
    check(vals2 == ['20.15 秒', '8.6 毫秒'] and page.evaluate("window.__MOCK_DECISION_REQUESTS__.length") == dt_base + 1,
          "第二份策略使用耗时缓存并显示对应数值", vals2)
    page.evaluate("window.__handleBack()")
    page.wait_for_timeout(120)
    page.click('.game-tab[data-tab="carbon"]')
    page.wait_for_timeout(500)
    page.locator('#list .card').filter(has_text='v2.5 pro').first.click()
    page.wait_for_timeout(280)
    page.wait_for_function("(() => { const n = document.querySelector('[data-detail-timing=\"game\"]'); return n && n.textContent.trim() !== '—'; })()", timeout=5000)
    cvals = [x.strip() for x in page.locator('[data-detail-timing]').all_inner_texts()]
    check(cvals == ['2.12 秒', '42.5 毫秒'] and page.evaluate("window.__MOCK_DECISION_REQUESTS__.length") == dt_base + 1,
          "捕碳策略详情显示平均每局/每步耗时并复用列表阶段缓存", cvals)
    page.evaluate("window.__handleBack()")
    page.wait_for_timeout(120)

    # ---- 双周榜：捕碳 ----
    page.click('#fortnightBtn')
    page.wait_for_selector('.fn-row')
    page.wait_for_timeout(200)
    check(page.locator('#sheet').get_attribute('data-sheet-kind') == 'fortnight', "点双周榜打开归档弹层")
    head_txt = " ".join(page.locator('#sheet .sheet-head').inner_text().split())
    check("双周榜" in head_txt and "捕碳竞技场 · 已冻结归档" in head_txt, "双周榜头部：标题与游戏、冻结归档说明", head_txt)
    tabs = page.locator('.fn-tabs button').all_inner_texts()
    check(tabs == ['大模型榜', '轻量榜'] and page.locator('.fn-tabs [data-value="heavy"]').get_attribute('aria-pressed') == 'true',
          "捕碳双周榜提供大模型榜/轻量榜切换", tabs)
    periods = [" ".join(x.split()) for x in page.locator('.fn-period').all_inner_texts()]
    check(len(periods) == 4 and periods[0] == "2026-12-14 最新" and periods[1] == "2026-12-01" and periods[2] == "2026-11-15",
          "双周榜期次按时间倒序并标注最新", periods)
    next_txt = page.locator('.fn-next').inner_text()
    check("下期归档 2026-12-28 00:00（北京时间）" in next_txt, "双周榜显示下期归档时间", next_txt)
    fn_head = " ".join(page.locator('.fn-card-head').inner_text().split())
    fn_note = page.locator('.fn-note').first.inner_text()
    check("大模型榜" in fn_head and "已冻结" in fn_head and "北京时间 2026-12-14 00:00 · 历史回算 · 共 200 名" in fn_note,
          "双周榜期次摘要：榜单/冻结/来源/人数", (fn_head, fn_note))
    first_row = " ".join(page.locator('.fn-row').first.inner_text().split())
    check(page.locator('.fn-row').count() == 200 and all(x in first_row for x in ["1", "Abhoth", "Cthulhu", "3608.2"]),
          "双周榜 Top200 行渲染：名次/策略/作者/分数", first_row)
    fn_reqs = page.evaluate("window.__MOCK_FORTNIGHT_REQUESTS__")
    check(fn_reqs[-1] == '/api/ui/fortnight/carbon/heavy/2026-12-14.json' and fn_reqs[0] == '/api/ui/fortnight/index.json',
          "双周榜请求索引与捕碳大模型榜文档", fn_reqs)
    page.screenshot(path=os.path.join(SHOTS, "updates_05_fortnight_390.png"))
    page.fill('#fnQuery', 'abhoth')
    page.wait_for_timeout(120)
    check(page.locator('.fn-row:visible').count() == 1 and page.locator('#fnResultMeta').inner_text() == "匹配 1 / 200 名"
          and page.locator('#sheet [data-fn-act="fn-clear"]').is_visible(), "双周榜搜索：按策略/作者过滤并显示匹配数量")
    page.click('#sheet [data-fn-act="fn-clear"]')
    page.wait_for_timeout(120)
    check(page.locator('.fn-row:visible').count() == 200 and page.input_value('#fnQuery') == ''
          and page.locator('#fnResultMeta').inner_text() == '' and page.locator('#sheet [data-fn-act="fn-clear"]').is_hidden(),
          "双周榜搜索：清除恢复全部")
    page.fill('#fnQuery', 'zzzz')
    page.wait_for_timeout(120)
    check(page.locator('.fn-row:visible').count() == 0 and page.locator('#fnEmpty').is_visible()
          and page.locator('#fnEmpty').inner_text() == "没有找到匹配的策略或作者。" and page.locator('#fnResultMeta').inner_text() == "匹配 0 / 200 名",
          "双周榜搜索：无匹配显示空状态")
    page.click('#sheet [data-fn-act="fn-clear"]')
    page.wait_for_timeout(100)
    page.click('.fn-tabs [data-value="light"]')
    page.wait_for_function("(() => { const b = document.querySelector('.fn-row .fn-main b'); return b && b.textContent.indexOf('豆神 v4.1pro') >= 0; })()", timeout=5000)
    page.wait_for_timeout(120)
    lrow = " ".join(page.locator('.fn-row').first.inner_text().split())
    check("轻量榜" in " ".join(page.locator('.fn-card-head').inner_text().split()) and all(x in lrow for x in ["豆神 v4.1pro", "豆包奶豆", "3293.7"])
          and page.evaluate("window.__MOCK_FORTNIGHT_REQUESTS__.slice(-1)[0]") == '/api/ui/fortnight/carbon/light/2026-12-14.json',
          "双周榜切到轻量榜加载对应榜单", lrow)
    # 失败与重试
    page.evaluate("window.__MOCK_FORTNIGHT_FAIL__ = 500")
    page.click('.fn-period:has-text("2026-12-01")')
    page.wait_for_selector('.fn-state')
    page.wait_for_timeout(120)
    err_txt = " ".join(page.locator('#sheet').inner_text().split())
    check("暂时无法读取双周榜" in err_txt and page.locator('#sheet [data-fn-act="retry"]').count() == 1, "双周榜加载失败显示重试", err_txt[:150])
    page.evaluate("window.__MOCK_FORTNIGHT_FAIL__ = 0")
    page.click('#sheet [data-fn-act="retry"]')
    page.wait_for_function("(() => { const b = document.querySelector('.fn-row .fn-main b'); return b && b.textContent.indexOf('豆神 v3.1pro') >= 0; })()", timeout=5000)
    page.wait_for_timeout(120)
    check("北京时间 2026-12-01 00:00" in page.locator('.fn-note').first.inner_text()
          and page.evaluate("window.__MOCK_FORTNIGHT_REQUESTS__.slice(-1)[0]") == '/api/ui/fortnight/carbon/light/2026-12-01.json',
          "双周榜点重试恢复并切换期次")
    page.click('.fn-period:has-text("2026-12-14")')
    page.wait_for_function("(() => { const b = document.querySelector('.fn-row .fn-main b'); return b && b.textContent.indexOf('豆神 v4.1pro') >= 0; })()", timeout=5000)
    page.click('.fn-tabs [data-value="heavy"]')
    page.wait_for_function("(() => { const b = document.querySelector('.fn-row .fn-main b'); return b && b.textContent.indexOf('Abhoth') >= 0; })()", timeout=5000)
    page.click('.fn-period:has-text("2026-11-01")')
    page.wait_for_function("(() => { const b = document.querySelector('.fn-row .fn-main b'); return b && b.textContent.indexOf('claude-opus-v71T') >= 0; })()", timeout=5000)
    page.wait_for_timeout(120)
    est_txt = " ".join(page.locator('#sheet').inner_text().split())
    check("估算展示分" in page.locator('.fn-chip.est').inner_text() and "共 12 名" in page.locator('.fn-note').first.inner_text()
          and "估算展示分仅供参考" in page.locator('.fn-foot-note').inner_text() and page.locator('.fn-row').count() == 12,
          "双周榜估算期次：标注估算展示分与说明", est_txt[:230])
    page.evaluate("window.__handleBack()")
    page.wait_for_timeout(150)
    before_reopen = len(page.evaluate("window.__MOCK_FORTNIGHT_REQUESTS__"))
    page.click('#fortnightBtn')
    page.wait_for_selector('.fn-row')
    page.wait_for_timeout(200)
    check(len(page.evaluate("window.__MOCK_FORTNIGHT_REQUESTS__")) == before_reopen and "2026-12-14" in page.locator('.fn-period.active').inner_text(),
          "再次打开双周榜默认回到最新期并复用缓存")
    page.evaluate("window.__handleBack()")
    page.wait_for_timeout(120)

    # ---- 双周榜：microRTS ----
    page.click('.game-tab[data-tab="mr"]')
    page.wait_for_timeout(500)
    page.click('#fortnightBtn')
    page.wait_for_function("(() => { const b = document.querySelector('.fn-row .fn-main b'); return b && b.textContent.indexOf('天玑56000') >= 0; })()", timeout=5000)
    page.wait_for_timeout(120)
    mr_sub = " ".join(page.locator('#sheet .sheet-head').inner_text().split())
    mr_row = " ".join(page.locator('.fn-row').first.inner_text().split())
    check("microRTS · 已冻结归档" in mr_sub and page.locator('.fn-tabs').count() == 0 and page.locator('.fn-period').count() == 2
          and all(x in mr_row for x in ["天玑56000", "Claude", "3098.3"]) and "共 198 名" in page.locator('.fn-note').first.inner_text()
          and page.evaluate("window.__MOCK_FORTNIGHT_REQUESTS__.slice(-1)[0]") == '/api/ui/fortnight/microrts/2026-12-14.json',
          "microRTS 双周榜：综合榜/期次/Top行", (mr_sub, mr_row))
    page.click('.fn-period:has-text("2026-12-01")')
    page.wait_for_function("(() => { const b = document.querySelector('.fn-row .fn-main b'); return b && b.textContent.indexOf('天玑12000') >= 0; })()", timeout=5000)
    page.wait_for_timeout(100)
    check("共 185 名" in page.locator('.fn-note').first.inner_text(), "microRTS 双周榜切换往期")
    page.evaluate("window.__handleBack()")
    page.wait_for_timeout(120)

    # ---- 双周榜：坦克 + 坦克耗时 ----
    page.click('.game-tab[data-tab="tanks"]')
    page.wait_for_timeout(500)
    page.click('#fortnightBtn')
    page.wait_for_function("(() => { const b = document.querySelector('.fn-row .fn-main b'); return b && b.textContent.indexOf('惊蛰') >= 0; })()", timeout=5000)
    page.wait_for_timeout(120)
    tk_row = " ".join(page.locator('.fn-row').first.inner_text().split())
    check("坦克混战 · 已冻结归档" in " ".join(page.locator('#sheet .sheet-head').inner_text().split())
          and page.locator('.fn-period').count() == 1 and "共 131 名" in page.locator('.fn-note').first.inner_text()
          and all(x in tk_row for x in ["惊蛰", "一天z7", "2011.9"])
          and page.evaluate("window.__MOCK_FORTNIGHT_REQUESTS__.slice(-1)[0]") == '/api/ui/fortnight/tanks/2026-12-14.json?score=p50-p95-v1'
          and "本期按封榜时的分榜数据和新综合分规则重算。" in page.locator('.fn-foot-note').inner_text(),
          "坦克双周榜：新版综合分接口与重算说明", tk_row)
    page.screenshot(path=os.path.join(SHOTS, "updates_06_tanks_fortnight_390.png"))
    page.evaluate("window.__handleBack()")
    page.wait_for_timeout(120)
    page.locator('#list .card').filter(has_text='XFY-6PJ05').first.click()
    page.wait_for_timeout(280)
    page.wait_for_function("(() => { const n = document.querySelector('[data-detail-timing=\"game\"]'); return n && n.textContent.trim() !== '—'; })()", timeout=5000)
    tvals = [x.strip() for x in page.locator('[data-detail-timing]').all_inner_texts()]
    check(tvals == ['暂无样本', '暂无样本'] and page.evaluate("window.__MOCK_DECISION_REQUESTS__.slice(-1)[0]") == '/api/ui/decision-times/tanks.json',
          "坦克策略无耗时样本时显示暂无样本", tvals)
    page.evaluate("window.__handleBack()")
    page.wait_for_timeout(120)

    # ---- 公开榜也有搜索与双周榜入口 ----
    page.click('.game-tab[data-tab="carbon"]')
    page.wait_for_timeout(450)
    page.evaluate("window.__app.enterPublic('豆包奶豆')")
    page.wait_for_selector('#list .card', timeout=5000)
    page.wait_for_timeout(200)
    check(page.locator('#fortnightBtn').is_visible() and page.locator('#listSearch').is_visible()
          and page.locator('#listQuery').get_attribute('placeholder') == "搜索策略或作者",
          "公开榜结果页同样提供搜索与双周榜入口")
    check(not errs, "中文新增功能主流程无 JS 报错", errs)
    ctx.close()

    # ---- 繁体中文（系统语言 zh-TW 自动识别 + 手动切换 + 保留原名） ----
    ctx2 = browser.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=2, locale="zh-TW")
    ctx2.add_init_script(build_real_mock("豆包奶豆"))
    page2 = ctx2.new_page()
    errs2 = []
    page2.on("pageerror", lambda e: errs2.append(str(e)))
    page2.goto(url)
    page2.wait_for_timeout(800)
    check(page2.evaluate("window.__app.resolvedLang()") == "zh-Hant"
          and page2.evaluate("document.documentElement.lang") == "zh-Hant"
          and page2.evaluate("document.documentElement.getAttribute('data-lang')") == "zh-Hant",
          "繁体系统（zh-TW）首次启动自动进入繁体中文")
    check(page2.locator('#listTitle').inner_text() == "我的策略" and page2.locator('#fortnightBtn').inner_text() == "雙週榜"
          and page2.locator('#listQuery').get_attribute('placeholder') == "搜索策略或作者"
          and page2.locator('#toTop').get_attribute('aria-label') == "回到頂部",
          "繁体界面：列表标题/双周榜/搜索/回到顶部文案")
    sum_trad = " ".join(page2.locator('#summary').inner_text().split())
    check("最高評分" in sum_trad and "綜合榜" in sum_trad and ".豆神 v2.5 pro" in sum_trad and "輕量榜" in page2.locator('#list').inner_text() and "極速" in page2.locator('#list').inner_text(),
          "繁体界面：摘要/榜单标签转换，策略名保持原样", sum_trad[:170])
    check(page2.locator('#listMeta').inner_text().startswith("共 3 份") and "更新於" in page2.locator('#listMeta').inner_text(),
          "繁体界面：列表元信息转换", page2.locator('#listMeta').inner_text())
    page2.screenshot(path=os.path.join(SHOTS, "updates_01_trad_list_390.png"))
    page2.click('.game-tab[data-tab="mr"]')
    page2.wait_for_timeout(550)
    mr_list_trad = page2.locator('#list').inner_text()
    check("小肥鱼v791" in mr_list_trad and "小肥魚" not in mr_list_trad and "總榜" in mr_list_trad,
          "繁体界面：microRTS 榜单名转换，策略名“小肥鱼”不被误转")
    page2.locator('#list .card').filter(has_text='小肥鱼v791').first.click()
    page2.wait_for_timeout(280)
    page2.wait_for_function("(() => { const n = document.querySelector('[data-detail-timing=\"game\"]'); return n && n.textContent.trim() !== '—'; })()", timeout=5000)
    tr_labels = page2.locator('.meta-row .k').all_inner_texts()
    tr_vals = [x.strip() for x in page2.locator('[data-detail-timing]').all_inner_texts()]
    check("平均每局耗時" in tr_labels and "平均每步耗時" in tr_labels and tr_vals == ["20.38 秒", "8.8 毫秒"],
          "繁体界面：平均耗时标签与数值", (tr_labels[-8:], tr_vals))
    check(page2.locator('#sheet [data-act="delete"]').inner_text() == "刪除" and page2.locator('#sheet [data-act="challenge"]').inner_text() == "追加評測",
          "繁体界面：策略操作按钮转换")
    page2.click('#sheet [data-act="delete"]')
    page2.wait_for_timeout(200)
    dlg_title = " ".join(page2.locator('#actionDialogTitle').inner_text().split())
    dlg_text = page2.locator('#actionDialogText').inner_text()
    check("確認刪除「小肥鱼v791」？" in dlg_title and "小肥魚" not in dlg_title and "刪除後將退出比賽" in dlg_text,
          "繁体界面：确认弹框转换且策略原名保留", (dlg_title, dlg_text[:50]))
    page2.click('#actionCancelBtn')
    page2.wait_for_timeout(120)
    page2.evaluate("window.__handleBack()")
    page2.wait_for_timeout(120)
    page2.click('.game-tab[data-tab="carbon"]')
    page2.wait_for_timeout(500)
    page2.click('#contextBar [data-ctx="career"]')
    page2.wait_for_selector('.cr-wrap')
    page2.wait_for_timeout(250)
    cr_trad = " ".join(page2.locator('#sheet').inner_text().split())
    check("個人主頁" in cr_trad and "歷史最高分" in cr_trad and "成長曲線" in cr_trad,
          "繁体界面：个人主页整体转换", cr_trad[:140])
    page2.evaluate("window.__handleBack()")
    page2.wait_for_timeout(120)
    page2.click('#settingsBtn')
    page2.wait_for_timeout(200)
    opts = page2.locator('#langOptions .set-opt').all_inner_texts()
    check(opts == ["跟隨系統", "簡體中文", "繁體中文", "English"] and page2.locator('#langOptions .set-opt.active').inner_text() == "跟隨系統",
          "繁体设置：四个语言选项与跟随系统选中态", opts)
    page2.click('#langOptions [data-value="zh"]')
    page2.wait_for_timeout(250)
    check(page2.locator('#listTitle').inner_text() == "我的策略" and page2.locator('#fortnightBtn').inner_text() == "双周榜"
          and page2.locator('#toTop').get_attribute('aria-label') == "回到顶部"
          and page2.evaluate("document.documentElement.getAttribute('data-lang')") == "zh", "设置切换简体中文立即生效并恢复静态文案")
    page2.click('#langOptions [data-value="zh-Hant"]')
    page2.wait_for_timeout(250)
    check(page2.locator('#fortnightBtn').inner_text() == "雙週榜" and page2.evaluate("document.documentElement.getAttribute('data-lang')") == "zh-Hant",
          "设置切回繁體中文立即生效")
    page2.click('#sheet [data-act="close"]')
    page2.wait_for_timeout(120)
    page2.reload()
    page2.wait_for_timeout(750)
    check(page2.evaluate("window.__app.resolvedLang()") == "zh-Hant" and page2.locator('#fortnightBtn').inner_text() == "雙週榜",
          "手动选择繁體中文后刷新仍保持")
    page2.click('#settingsBtn')
    page2.wait_for_timeout(180)
    page2.click('#langOptions [data-value="system"]')
    page2.wait_for_timeout(200)
    check(page2.evaluate("window.__app.resolvedLang()") == "zh-Hant" and page2.locator('#langOptions .set-opt.active').inner_text() == "跟隨系統",
          "繁体系统切回跟随系统仍为繁體中文")
    page2.click('#sheet [data-act="close"]')
    page2.wait_for_timeout(150)
    page2.click('.game-tab[data-tab="carbon"]')
    page2.wait_for_timeout(450)
    page2.click('#fortnightBtn')
    page2.wait_for_selector('.fn-row')
    page2.wait_for_timeout(200)
    fn_trad_head = " ".join(page2.locator('#sheet .sheet-head').inner_text().split())
    fn_trad_note = page2.locator('.fn-note').first.inner_text()
    check("雙週榜" in fn_trad_head and "捕碳競技場 · 已凍結歸檔" in fn_trad_head
          and page2.locator('.fn-tabs button').all_inner_texts() == ["大模型榜", "輕量榜"]
          and "最新" in page2.locator('.fn-period').first.inner_text()
          and "下期歸檔 2026-12-28 00:00（北京時間）" in page2.locator('.fn-next').inner_text()
          and "已凍結" in page2.locator('.fn-card-head').inner_text()
          and "北京時間 2026-12-14 00:00 · 歷史回算 · 共 200 名" in fn_trad_note,
          "繁体双周榜：标题/标签/期次/说明转换", (fn_trad_head, fn_trad_note))
    page2.fill('#fnQuery', 'abhoth')
    page2.wait_for_timeout(120)
    check(page2.locator('#fnResultMeta').inner_text() == "匹配 1 / 200 名" and page2.locator('.fn-row:visible').count() == 1,
          "繁体双周榜：搜索匹配数量转换")
    page2.screenshot(path=os.path.join(SHOTS, "updates_02_trad_fortnight_390.png"))
    check(not errs2, "繁体中文主流程无 JS 报错", errs2)
    ctx2.close()

    # ---- 繁体 + 320px（zh-HK 系统识别 + 布局） ----
    ctx3 = browser.new_context(viewport={"width": 320, "height": 690}, locale="zh-HK")
    ctx3.add_init_script(build_real_mock("豆包奶豆"))
    page3 = ctx3.new_page()
    errs3 = []
    page3.on("pageerror", lambda e: errs3.append(str(e)))
    page3.goto(url)
    page3.wait_for_timeout(800)
    check(page3.evaluate("window.__app.resolvedLang()") == "zh-Hant", "繁体系统（zh-HK）自动识别为繁體中文")
    over3 = page3.evaluate("Math.max(document.documentElement.scrollWidth, document.body.scrollWidth) - window.innerWidth")
    head_over3 = page3.evaluate("(() => { const h = document.getElementById('listHead'); return h.scrollWidth - h.clientWidth; })()")
    check(over3 <= 0 and head_over3 <= 1, "320px 繁体列表头部无横向溢出", (over3, head_over3))
    page3.click('#fortnightBtn')
    page3.wait_for_selector('.fn-row')
    page3.wait_for_timeout(150)
    fn_over3 = page3.evaluate("(() => { const w = document.querySelector('.fn-wrap'); const s = document.getElementById('sheet'); return [w ? w.scrollWidth - w.clientWidth : 0, s.scrollWidth - s.clientWidth]; })()")
    check(fn_over3[0] <= 1 and fn_over3[1] <= 1, "320px 繁体双周榜无横向溢出", fn_over3)
    page3.screenshot(path=os.path.join(SHOTS, "updates_03_trad_320.png"))
    page3.evaluate("window.__handleBack()")
    page3.wait_for_timeout(120)
    page3.click('#settingsBtn')
    page3.wait_for_timeout(200)
    lang_geo = page3.evaluate("""() => {
      const els = [...document.querySelectorAll('#langOptions .set-opt')];
      return {tops: [...new Set(els.map(x => Math.round(x.getBoundingClientRect().top)))].length,
              lefts: [...new Set(els.map(x => Math.round(x.getBoundingClientRect().left)))].length,
              count: els.length};
    }""")
    set_over3 = page3.evaluate("(() => { const s = document.getElementById('sheet'); return s.scrollWidth - s.clientWidth; })()")
    check(lang_geo == {"tops": 2, "lefts": 2, "count": 4} and set_over3 <= 0, "设置面板四语言呈 2×2 排列且无溢出", (lang_geo, set_over3))
    check(not errs3, "320px 繁体界面无 JS 报错", errs3)
    ctx3.close()

    # ---- 英文 + 320px：新增功能翻译与溢出 ----
    ctx4 = browser.new_context(viewport={"width": 320, "height": 700}, locale="zh-CN")
    ctx4.add_init_script(build_real_mock("豆包奶豆"))
    page4 = ctx4.new_page()
    errs4 = []
    page4.on("pageerror", lambda e: errs4.append(str(e)))
    page4.goto(url)
    page4.wait_for_timeout(700)
    page4.click('#settingsBtn')
    page4.wait_for_timeout(150)
    page4.click('#langOptions [data-value="en"]')
    page4.wait_for_timeout(250)
    page4.click('#sheet [data-act="close"]')
    page4.wait_for_timeout(100)
    check(page4.locator('#listTitle').inner_text() == "My Strategies" and page4.locator('#fortnightBtn').inner_text() == "Fortnights"
          and page4.locator('#listQuery').get_attribute('placeholder') == "Search strategies or authors"
          and page4.locator('#toTop').get_attribute('aria-label') == "Back to top",
          "英文界面：新增入口与搜索/回到顶部文案")
    over4 = page4.evaluate("Math.max(document.documentElement.scrollWidth, document.body.scrollWidth) - window.innerWidth")
    head_over4 = page4.evaluate("(() => { const h = document.getElementById('listHead'); return h.scrollWidth - h.clientWidth; })()")
    check(over4 <= 0 and head_over4 <= 1, "320px 英文列表头部无横向溢出", (over4, head_over4))
    page4.fill('#listQuery', 'v4.2')
    page4.wait_for_timeout(150)
    check(page4.locator('#list .card').count() == 1 and page4.locator('#listMeta').inner_text().startswith('Showing 1 / 3'), "英文列表搜索匹配数量翻译")
    page4.fill('#listQuery', 'zzzz')
    page4.wait_for_timeout(150)
    en_empty = " ".join(page4.locator('#list').inner_text().split())
    check("No matching strategies" in en_empty and "Clear search" in en_empty, "英文列表搜索无结果文案", en_empty[:160])
    page4.click('#list [data-state-act="clear-query"]')
    page4.wait_for_timeout(120)
    page4.locator('#list .card').filter(has_text='v2.5 pro').first.click()
    page4.wait_for_timeout(280)
    page4.wait_for_function("(() => { const n = document.querySelector('[data-detail-timing=\"game\"]'); return n && n.textContent.trim() !== '—'; })()", timeout=5000)
    en_labels = page4.locator('.meta-row .k').all_inner_texts()
    en_vals = [x.strip() for x in page4.locator('[data-detail-timing]').all_inner_texts()]
    check("Avg time per game" in en_labels and "Avg time per step" in en_labels and en_vals == ["2.12 s", "42.5 ms"],
          "英文策略详情：平均耗时标签与单位翻译", en_vals)
    page4.evaluate("window.__handleBack()")
    page4.wait_for_timeout(120)
    page4.click('#fortnightBtn')
    page4.wait_for_function("(() => { const b = document.querySelector('.fn-row .fn-main b'); return b && b.textContent.indexOf('Abhoth') >= 0; })()", timeout=5000)
    page4.wait_for_timeout(150)
    en_head = " ".join(page4.locator('#sheet .sheet-head').inner_text().split())
    check("Fortnight Archive" in en_head and "Carbon Arena · Frozen archive" in en_head
          and page4.locator('.fn-tabs button').all_inner_texts() == ["Foundation Model", "Lightweight Board"]
          and "Next archive 2026-12-28 00:00 (Beijing time)" in page4.locator('.fn-next').inner_text()
          and "Frozen" in page4.locator('.fn-card-head').inner_text()
          and "Beijing time 2026-12-14 00:00 · Reconstructed · 200 ranked" in page4.locator('.fn-note').first.inner_text()
          and page4.locator('#fnQuery').get_attribute('placeholder') == "Search strategies or authors",
          "英文双周榜：标题/标签/期次/说明完整翻译", (en_head, page4.locator('.fn-note').first.inner_text()))
    page4.fill('#fnQuery', 'abhoth')
    page4.wait_for_timeout(120)
    check(page4.locator('#fnResultMeta').inner_text() == "1 / 200 matched" and page4.locator('.fn-row:visible').count() == 1, "英文双周榜搜索匹配数量翻译")
    page4.click('#sheet [data-fn-act="fn-clear"]')
    page4.wait_for_timeout(100)
    page4.click('.fn-period:has-text("2026-11-01")')
    page4.wait_for_function("(() => { const b = document.querySelector('.fn-row .fn-main b'); return b && b.textContent.indexOf('claude-opus-v71T') >= 0; })()", timeout=5000)
    page4.wait_for_timeout(120)
    en_est = " ".join(page4.locator('#sheet').inner_text().split())
    check(page4.locator('.fn-chip.est').inner_text() == "Estimated display points"
          and "Estimated display points are for reference only" in page4.locator('.fn-foot-note').inner_text()
          and "Beijing time 2026-11-01 00:00 · Reconstructed · 12 ranked" in page4.locator('.fn-note').first.inner_text(),
          "英文双周榜估算期次与说明翻译", en_est[:200])
    fn_over4 = page4.evaluate("(() => { const w = document.querySelector('.fn-wrap'); const s = document.getElementById('sheet'); return [w ? w.scrollWidth - w.clientWidth : 0, s.scrollWidth - s.clientWidth]; })()")
    check(fn_over4[0] <= 1 and fn_over4[1] <= 1, "320px 英文双周榜无横向溢出", fn_over4)
    page4.screenshot(path=os.path.join(SHOTS, "updates_04_en_fortnight_320.png"))
    page4.evaluate("window.__handleBack()")
    page4.wait_for_timeout(120)
    page4.click('#settingsBtn')
    page4.wait_for_timeout(180)
    page4.click('#langOptions [data-value="zh-Hant"]')
    page4.wait_for_timeout(250)
    check(page4.locator('#listTitle').inner_text() == "我的策略" and page4.locator('#fortnightBtn').inner_text() == "雙週榜"
          and page4.locator('#toTop').get_attribute('aria-label') == "回到頂部", "英文切到繁體中文時静态文案同步更新")
    page4.click('#langOptions [data-value="zh"]')
    page4.wait_for_timeout(250)
    check(page4.locator('#listTitle').inner_text() == "我的策略" and page4.locator('#fortnightBtn').inner_text() == "双周榜"
          and page4.locator('#toTop').get_attribute('aria-label') == "回到顶部" and page4.locator('#toTop').get_attribute('title') == "回到顶部",
          "英文切回简体中文时静态文案与属性完整恢复")
    check(not errs4, "英文新增功能流程无 JS 报错", errs4)
    ctx4.close()


def run_ui_avatar_test(browser, url):
    print("== M. 官网头像显示：顶部/账号/设置/个人主页/策略详情、刷新与失败回退 ==")
    av = AVATAR_FIX["avatars"]
    imgs = AVATAR_FIX["images"]
    h_user, h_cjc, h_baby = av["豆包奶豆"], av["cjc_de_ds"], av["BabyModel"]
    img_user, img_cjc, img_baby = imgs[h_user], imgs[h_cjc], imgs[h_baby]
    missing_hash = "0" * 64

    ctx = browser.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=2, locale="zh-CN")
    ctx.add_init_script(build_real_mock("豆包奶豆"))
    page = ctx.new_page()
    errs = []
    page.on("pageerror", lambda e: errs.append(str(e)))
    page.goto(url)
    page.wait_for_timeout(750)
    page.wait_for_selector('#avatarDot img.avatar-photo', timeout=5000)
    page.wait_for_function("document.querySelector('#avatarDot img.avatar-photo').naturalWidth > 0", timeout=5000)
    top = page.evaluate("""() => {
      const dot = document.getElementById('avatarDot');
      const img = dot.querySelector('img.avatar-photo');
      return {
        src: img.getAttribute('src'), nw: img.naturalWidth, nh: img.naturalHeight,
        fit: getComputedStyle(img).objectFit,
        name: dot.getAttribute('data-avatar-name'), noI18n: dot.hasAttribute('data-no-i18n'),
        cls: dot.className, label: document.getElementById('avatarName').innerText,
        bad: window.__app.avatarHash('BadAuthor'), good: window.__app.avatarHash('豆包奶豆')
      };
    }""")
    check(top["src"] == img_user and top["nw"] == 128 and top["nh"] == 128 and top["fit"] == "cover",
          "登录用户顶部胶囊显示官网头像（128×128，cover 裁切）", (top["nw"], top["nh"], top["fit"]))
    check(top["name"] == "豆包奶豆" and top["noI18n"] and top["cls"] == "avatar-dot" and top["label"] == "豆包奶豆",
          "顶部头像保留用户名与不翻译保护，普通登录态样式正确", top)
    check(top["bad"] == "" and top["good"] == h_user, "头像索引过滤非法 hash，合法作者映射正确", (top["bad"], top["good"]))
    check(page.evaluate("window.__MOCK_AVATAR_INDEX_REQUESTS__") == ["/api/avatars"], "启动时只拉取一次头像索引")
    reqs = page.evaluate("window.__MOCK_AVATAR_IMAGE_REQUESTS__")
    check(reqs == ["/avatars/" + h_user + ".png"], "顶部头像通过原生桥按 hash 路径只请求一次", reqs)
    page.screenshot(path=os.path.join(SHOTS, "avatar_01_topbar_390.png"))

    # 账号弹层
    page.click('#accountBtn')
    page.wait_for_selector('#sheet .avatar-xl img.avatar-photo', timeout=5000)
    page.wait_for_function("document.querySelector('#sheet .avatar-xl img.avatar-photo').naturalWidth > 0", timeout=5000)
    check(page.locator('#sheet .avatar-xl img.avatar-photo').get_attribute('src') == img_user
          and page.locator('#sheet .avatar-xl').get_attribute('data-avatar-name') == '豆包奶豆',
          "账号弹层大头像显示用户头像")
    page.screenshot(path=os.path.join(SHOTS, "avatar_02_account_390.png"))
    page.evaluate("window.__handleBack()")
    page.wait_for_timeout(120)

    # 设置页
    page.click('#settingsBtn')
    page.wait_for_selector('#sheet .settings-avatar img.avatar-photo', timeout=5000)
    check(page.locator('#sheet .settings-avatar img.avatar-photo').get_attribute('src') == img_user,
          "设置页账号卡片显示用户头像")
    page.evaluate("window.__handleBack()")
    page.wait_for_timeout(120)

    # 个人主页（捕碳）
    page.click('#contextBar [data-ctx="career"]')
    page.wait_for_selector('.cr-avatar img.avatar-photo', timeout=5000)
    page.wait_for_function("document.querySelector('.cr-avatar img.avatar-photo').naturalWidth > 0", timeout=5000)
    check(page.locator('.cr-avatar img.avatar-photo').get_attribute('src') == img_user
          and page.locator('.cr-avatar').get_attribute('data-avatar-name') == '豆包奶豆',
          "个人主页（捕碳）头部显示用户头像")
    page.screenshot(path=os.path.join(SHOTS, "avatar_03_career_390.png"))
    page.evaluate("window.__handleBack()")
    page.wait_for_timeout(120)

    # 策略详情作者行
    page.locator('#list .card').filter(has_text='v2.5 pro').first.click()
    page.wait_for_selector('.detail-avatar img.avatar-photo', timeout=5000)
    check(page.locator('.detail-avatar img.avatar-photo').get_attribute('src') == img_user
          and page.locator('.detail-author').inner_text().startswith('豆包奶豆'),
          "策略详情作者行显示作者小头像")
    page.evaluate("window.__handleBack()")
    page.wait_for_timeout(120)
    check(page.evaluate("window.__MOCK_AVATAR_IMAGE_REQUESTS__.length") == 1,
          "多处头像共用同一内存图片缓存，不重复请求原生图片", page.evaluate("window.__MOCK_AVATAR_IMAGE_REQUESTS__"))

    # 刷新：图片下载失败时回退首字，恢复后手动刷新可重试新头像
    page.evaluate("window.__MOCK_AVATARS__ = {'豆包奶豆': " + json.dumps(h_cjc) + "}; window.__MOCK_AVATAR_IMAGE_FAIL__ = true")
    req_idx = page.evaluate("window.__MOCK_AVATAR_INDEX_REQUESTS__.length")
    page.click('#refreshBtn')
    page.wait_for_function("window.__MOCK_AVATAR_INDEX_REQUESTS__.length > " + str(req_idx), timeout=5000)
    page.wait_for_function("!document.querySelector('#avatarDot img.avatar-photo') && document.getElementById('avatarDot').innerText.indexOf('豆') >= 0", timeout=5000)
    check(page.evaluate("window.__MOCK_AVATAR_IMAGE_REQUESTS__.slice(-1)[0]") == "/avatars/" + h_cjc + ".png",
          "手动刷新重新拉取头像索引并请求新头像")
    check(page.locator('#avatarDot img.avatar-photo').count() == 0 and page.locator('#avatarDot').inner_text().strip() == '豆',
          "头像图片下载失败时不影响页面并回退显示用户名首字")
    page.evaluate("window.__MOCK_AVATAR_IMAGE_FAIL__ = false")
    req_idx = page.evaluate("window.__MOCK_AVATAR_INDEX_REQUESTS__.length")
    page.click('#refreshBtn')
    page.wait_for_function("window.__MOCK_AVATAR_INDEX_REQUESTS__.length > " + str(req_idx), timeout=5000)
    page.wait_for_selector('#avatarDot img.avatar-photo', timeout=5000)
    page.wait_for_function("document.getElementById('avatarDot').querySelector('img.avatar-photo').naturalWidth > 0", timeout=5000)
    check(page.locator('#avatarDot img.avatar-photo').get_attribute('src') == img_cjc,
          "图片失败缓存不永久阻断，刷新恢复后显示新上传头像")
    # 索引失败保留旧头像
    page.evaluate("window.__MOCK_AVATAR_FAIL__ = true")
    req_idx = page.evaluate("window.__MOCK_AVATAR_INDEX_REQUESTS__.length")
    page.click('#refreshBtn')
    page.wait_for_function("window.__MOCK_AVATAR_INDEX_REQUESTS__.length > " + str(req_idx), timeout=5000)
    page.wait_for_timeout(250)
    check(page.locator('#avatarDot img.avatar-photo').count() == 1 and page.locator('#avatarDot img.avatar-photo').get_attribute('src') == img_cjc,
          "头像索引接口失败时保留已显示头像，不清空界面")
    page.evaluate("window.__MOCK_AVATAR_FAIL__ = false")
    # 恢复默认映射并刷新
    page.evaluate("window.__MOCK_AVATARS__ = " + json.dumps(AVATAR_FIX["avatars"], ensure_ascii=False))
    req_idx = page.evaluate("window.__MOCK_AVATAR_INDEX_REQUESTS__.length")
    page.click('#refreshBtn')
    page.wait_for_function("window.__MOCK_AVATAR_INDEX_REQUESTS__.length > " + str(req_idx), timeout=5000)
    page.wait_for_function("document.getElementById('avatarDot').querySelector('img.avatar-photo') && document.getElementById('avatarDot').querySelector('img.avatar-photo').src === " + json.dumps(img_user), timeout=5000)
    check(page.locator('#avatarDot img.avatar-photo').get_attribute('src') == img_user, "恢复头像映射并刷新后顶部头像回到新映射")

    # 另外两个游戏的个人主页头像
    page.click('.game-tab[data-tab="mr"]')
    page.wait_for_timeout(500)
    page.click('#contextBar [data-ctx="career"]')
    page.wait_for_selector('.cr-avatar img.avatar-photo', timeout=5000)
    check(page.locator('.cr-avatar img.avatar-photo').get_attribute('src') == img_user
          and page.locator('.cr-avatar').get_attribute('data-avatar-name') == '豆包奶豆',
          "microRTS 个人主页显示当前账号头像")
    page.evaluate("window.__handleBack()")
    page.wait_for_timeout(120)
    page.click('.game-tab[data-tab="tanks"]')
    page.wait_for_timeout(500)
    page.click('#contextBar [data-ctx="career"]')
    page.wait_for_selector('.cr-avatar img.avatar-photo', timeout=5000)
    check(page.locator('.cr-avatar img.avatar-photo').get_attribute('src') == img_user
          and page.locator('.cr-avatar').get_attribute('data-avatar-name') == '豆包奶豆',
          "坦克混战个人主页显示当前账号头像")
    page.evaluate("window.__handleBack()")
    page.wait_for_timeout(120)

    # 语言切换后头像不丢
    page.click('.game-tab[data-tab="carbon"]')
    page.wait_for_timeout(450)
    page.click('#settingsBtn')
    page.wait_for_timeout(150)
    page.click('#langOptions [data-value="zh-Hant"]')
    page.wait_for_timeout(300)
    check(page.locator('.settings-avatar img.avatar-photo').count() == 1
          and page.locator('.settings-avatar img.avatar-photo').get_attribute('src') == img_user,
          "切换繁体中文后设置页头像保持显示")
    page.evaluate("window.__handleBack()")
    page.wait_for_timeout(120)
    page.wait_for_selector('#avatarDot img.avatar-photo', timeout=3000)
    check(page.locator('#avatarDot img.avatar-photo').get_attribute('src') == img_user,
          "切换繁体中文后顶部头像保持显示")
    check(not errs, "已登录头像主流程无 JS 报错", errs)
    ctx.close()

    # 未登录 -> 公开榜查询作者头像
    ctx2 = browser.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=2, locale="zh-CN")
    ctx2.add_init_script(build_real_mock(None))
    page2 = ctx2.new_page()
    errs2 = []
    page2.on("pageerror", lambda e: errs2.append(str(e)))
    page2.goto(url)
    page2.wait_for_timeout(750)
    check(page2.locator('#avatarDot img.avatar-photo').count() == 0 and page2.locator('#avatarDot').inner_text().strip() == '访'
          and 'guest' in (page2.locator('#avatarDot').get_attribute('class') or ''),
          "未登录游客仍显示访客占位头像")
    page2.evaluate("window.__app.enterPublic('豆包奶豆')")
    page2.wait_for_selector('#list .card', timeout=5000)
    page2.wait_for_selector('#avatarDot img.avatar-photo', timeout=5000)
    page2.wait_for_function("document.getElementById('avatarDot').querySelector('img.avatar-photo').naturalWidth > 0", timeout=5000)
    check(page2.locator('#avatarDot img.avatar-photo').get_attribute('src') == img_user
          and page2.locator('#avatarDot').get_attribute('data-avatar-name') == '豆包奶豆'
          and 'public' in (page2.locator('#avatarDot').get_attribute('class') or ''),
          "公开榜查询模式顶部胶囊显示该作者头像")
    page2.locator('#list .card').filter(has_text='v2.5 pro').first.click()
    page2.wait_for_selector('.detail-avatar img.avatar-photo', timeout=5000)
    check(page2.locator('.detail-avatar img.avatar-photo').get_attribute('src') == img_user, "公开榜策略详情作者行显示头像")
    page2.click('#sheet [data-act="career"]')
    page2.wait_for_selector('.cr-avatar img.avatar-photo', timeout=5000)
    check(page2.locator('.cr-avatar img.avatar-photo').get_attribute('src') == img_user
          and page2.locator('.cr-avatar').get_attribute('data-avatar-name') == '豆包奶豆',
          "公开模式作者主页显示头像")
    check(not errs2, "未登录公开榜头像流程无 JS 报错", errs2)
    ctx2.close()

    # 繁体 + 320px 窄屏头像布局
    ctx3 = browser.new_context(viewport={"width": 320, "height": 690}, locale="zh-TW")
    ctx3.add_init_script(build_real_mock("豆包奶豆"))
    page3 = ctx3.new_page()
    errs3 = []
    page3.on("pageerror", lambda e: errs3.append(str(e)))
    page3.goto(url)
    page3.wait_for_timeout(750)
    page3.wait_for_selector('#avatarDot img.avatar-photo', timeout=5000)
    geo = page3.evaluate("""() => {
      const r = document.getElementById('avatarDot').getBoundingClientRect();
      return {w: Math.round(r.width), h: Math.round(r.height),
              over: Math.max(document.documentElement.scrollWidth, document.body.scrollWidth) - window.innerWidth};
    }""")
    check(geo["w"] == 22 and geo["h"] == 22 and geo["over"] <= 0, "320px 繁体窄屏顶部头像尺寸正常且无横向溢出", geo)
    page3.screenshot(path=os.path.join(SHOTS, "avatar_05_trad_320.png"))
    page3.click('#accountBtn')
    page3.wait_for_selector('#sheet .avatar-xl img.avatar-photo', timeout=5000)
    sheet_over = page3.evaluate("(() => { const s = document.getElementById('sheet'); return s.scrollWidth - s.clientWidth; })()")
    check(page3.locator('#sheet .avatar-xl img.avatar-photo').count() == 1 and sheet_over <= 0,
          "320px 繁体账号弹层头像显示且不撑破布局", sheet_over)
    check(not errs3, "320px 繁体头像流程无 JS 报错", errs3)
    ctx3.close()

    # 英文游客回退文案 + 英文已登录头像
    ctx4 = browser.new_context(viewport={"width": 320, "height": 700}, locale="en-US")
    ctx4.add_init_script(build_real_mock(None))
    page4 = ctx4.new_page()
    errs4 = []
    page4.on("pageerror", lambda e: errs4.append(str(e)))
    page4.goto(url)
    page4.wait_for_timeout(750)
    check(page4.locator('#avatarDot').inner_text().strip() == 'G' and page4.locator('#avatarDot img.avatar-photo').count() == 0,
          "英文访客占位头像显示 G")
    check(not errs4, "英文游客头像流程无 JS 报错", errs4)
    ctx4.close()


def run_ui_submit_test(browser, url):
    print("== N. 策略提交：入口/校验/文件与粘贴/忙碌保护/成功与失败/三语窄屏 ==")

    ctx = browser.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=2, locale="zh-CN")
    ctx.add_init_script(build_real_mock("豆包奶豆"))
    page = ctx.new_page()
    errs = []
    page.on("pageerror", lambda e: errs.append(str(e)))
    page.goto(url)
    page.wait_for_timeout(750)

    # ---- 入口：上下文栏 / 账号弹层 / 设置页 ----
    check(page.locator('#contextBar [data-ctx="submit"]').inner_text().strip() == "提交",
          "我的策略上下文栏提供提交快捷入口")
    page.click('#contextBar [data-ctx="submit"]')
    page.wait_for_selector('#submitForm', timeout=5000)
    check(page.locator('#sheet').get_attribute('data-sheet-kind') == 'submit'
          and page.locator('#sheet h2').inner_text() == "提交策略",
          "点击提交入口打开策略提交弹层")
    quota_line = page.locator('.submit-quota-line').inner_text()
    check('今天还可以提交 10 次' in quota_line and '10 分钟内最多 2 次' in quota_line and '北京时间零点重置' in quota_line,
          "提交弹层显示剩余额度与提交频率限制", quota_line)
    check(page.evaluate("window.__MOCK_PREPARE_COUNT__") == 1, "打开提交弹层时预热官网防机器人校验")
    page.screenshot(path=os.path.join(SHOTS, "submit_01_file_390.png"))
    page.click('#sheet [data-act="close"]')
    page.wait_for_selector('#sheet', state='hidden', timeout=3000)

    page.click('#accountBtn')
    page.wait_for_selector('#sheet .sheet-actions .btn', timeout=3000)
    first_btn = page.locator('#sheet .sheet-actions .btn').first
    check(first_btn.inner_text().strip() == "提交策略" and 'primary' in (first_btn.get_attribute('class') or ''),
          "账号弹层首项提供“提交策略”主按钮")
    first_btn.click()
    page.wait_for_selector('#submitForm', timeout=3000)
    check(page.locator('#sheet').get_attribute('data-sheet-kind') == 'submit', "账号弹层可直接切换到提交策略弹层")
    page.evaluate("window.__handleBack()")
    page.wait_for_selector('#sheet', state='hidden', timeout=3000)

    page.click('#settingsBtn')
    page.wait_for_selector('#sheet .settings-row .btn[data-value="submit"]', timeout=3000)
    check(page.locator('#sheet .settings-row .btn[data-value="submit"]').inner_text().strip() == "上传",
          "设置页账号区域提供策略上传入口")
    page.click('#sheet .settings-row .btn[data-value="submit"]')
    page.wait_for_selector('#submitForm', timeout=3000)
    check(page.locator('#sheet').get_attribute('data-sheet-kind') == 'submit', "设置页可打开提交策略弹层")
    page.evaluate("window.__handleBack()")
    page.wait_for_selector('#sheet', state='hidden', timeout=3000)

    # ---- 表单校验 ----
    page.click('#contextBar [data-ctx="submit"]')
    page.wait_for_selector('#submitForm', timeout=3000)
    page.click('#submitBtn')
    page.wait_for_timeout(80)
    check(page.locator('#submitError').inner_text() == "策略名称至少需要 2 个字符", "空策略名给出明确校验提示")
    page.fill('#submitName', 'A')
    page.click('#submitBtn')
    page.wait_for_timeout(80)
    check(page.locator('#submitError').inner_text() == "策略名称至少需要 2 个字符", "过短策略名被拦截")
    page.fill('#submitName', '测试策略A')
    page.click('#submitBtn')
    page.wait_for_timeout(80)
    check(page.locator('#submitError').inner_text() == "请选择非空 .py 策略文件", "未选择文件时拦截提交")
    check(len(page.evaluate("window.__MOCK_SUBMIT_CALLS__")) == 0, "校验失败不调用原生上传")

    page.click('[data-submit-mode="paste"]')
    check(page.locator('#submitPastePanel').is_visible() and not page.locator('#submitFilePanel').is_visible(),
          "可切换到粘贴代码模式")
    page.click('#submitBtn')
    page.wait_for_timeout(80)
    check(page.locator('#submitError').inner_text() == "请粘贴完整的 Python 策略代码", "粘贴代码为空时拦截提交")
    code_text = "def agent(observation, configuration):\n    return {}  # 中文注释\n"
    page.fill('#submitCode', code_text)
    expected_bytes = len(code_text.encode('utf-8'))
    expected_count = "UTF-8 %s / 10,000,000 字节（10 MB）" % format(expected_bytes, ",")
    check(page.locator('#submitCodeCount').inner_text() == expected_count,
          "粘贴代码按 UTF-8 字节数实时计数", page.locator('#submitCodeCount').inner_text())
    page.screenshot(path=os.path.join(SHOTS, "submit_02_paste_390.png"))
    page.click('[data-submit-mode="file"]')
    check(page.locator('#submitFilePanel').is_visible() and not page.locator('#submitPastePanel').is_visible(),
          "可切回文件上传模式")

    # ---- 文件选择与错误回退 ----
    def set_pick(res, delay=None):
        page.evaluate("(res) => { window.__MOCK_PICK_RESULT__ = res; }", res)
        if delay is not None:
            page.evaluate("(d) => { window.__MOCK_PICK_DELAY__ = d; }", delay)

    set_pick({"ok": False, "code": "cancelled"})
    page.click('[data-submit-act="pick-file"]')
    page.wait_for_timeout(100)
    check(page.locator('#submitError').inner_text() == "" and page.locator('.upload-picker').count() == 1,
          "取消文件选择不报错并保持空状态")

    set_pick({"ok": False, "code": "not_py"})
    page.click('[data-submit-act="pick-file"]')
    page.wait_for_timeout(100)
    check(page.locator('#submitError').inner_text() == "请选择 .py 格式的 Python 策略文件",
          "非 .py 文件被拒绝", page.locator('#submitError').inner_text())
    set_pick({"ok": False, "code": "too_large"})
    page.click('[data-submit-act="pick-file"]')
    page.wait_for_timeout(100)
    check(page.locator('#submitError').inner_text() == "文件超过 10 MB，请换一个小一点的 .py 文件", "超大文件提示明确")
    set_pick({"ok": False, "code": "empty"})
    page.click('[data-submit-act="pick-file"]')
    page.wait_for_timeout(100)
    check(page.locator('#submitError').inner_text() == "文件内容为空，请选择非空 .py 文件", "空文件提示明确")
    set_pick({"ok": False, "code": "read_failed"})
    page.click('[data-submit-act="pick-file"]')
    page.wait_for_timeout(100)
    check(page.locator('#submitError').inner_text() == "无法读取所选文件，请重试或换一个文件", "读取失败提示明确")

    set_pick({"ok": True, "handle": "fA", "name": "alpha_strategy.py", "size": 2345}, delay=120)
    page.click('[data-submit-act="pick-file"]')
    page.wait_for_timeout(25)
    check(page.locator('.upload-picker').is_disabled() and '正在打开文件选择器' in page.locator('.upload-picker').inner_text(),
          "打开文件选择器期间显示忙碌状态并禁用按钮")
    page.wait_for_selector('.upload-file-card', timeout=3000)
    check(page.locator('.upload-file-info b').inner_text() == "alpha_strategy.py"
          and '2.3 KB' in page.locator('.upload-file-info small').inner_text()
          and '已选择' in page.locator('.upload-file-info small').inner_text(),
          "选择文件后显示文件名、大小与已选择状态")
    check(page.locator('#submitError').inner_text() == "", "成功选择文件后清除旧错误提示")

    set_pick({"ok": True, "handle": "fB", "name": "中文策略_very_long_filename_for_narrow_test.py", "size": 1500000}, delay=5)
    page.click('[data-submit-act="pick-file"]')
    page.wait_for_function("document.querySelector('.upload-file-info b') && document.querySelector('.upload-file-info b').textContent.indexOf('中文策略') === 0", timeout=3000)
    check('1.50 MB' in page.locator('.upload-file-info small').inner_text(), "更换文件后更新文件名与大小")
    check('fA' in page.evaluate("window.__MOCK_FILE_CLEARED__"), "更换文件时释放旧的已选文件句柄", page.evaluate("window.__MOCK_FILE_CLEARED__"))
    page.screenshot(path=os.path.join(SHOTS, "submit_03_selected_390.png"))

    # 关闭弹层也要释放文件句柄
    page.evaluate("window.__handleBack()")
    page.wait_for_selector('#sheet', state='hidden', timeout=3000)
    check('fB' in page.evaluate("window.__MOCK_FILE_CLEARED__"), "关闭提交弹层时释放已选文件句柄")

    # ---- 文件上传成功：忙碌保护、参数、额度刷新 ----
    page.click('#contextBar [data-ctx="submit"]')
    page.wait_for_selector('#submitForm', timeout=3000)
    page.fill('#submitName', '  文件策略V1  ')
    page.fill('#submitDesc', '  一句话说明  ')
    page.check('#submitPublic')
    set_pick({"ok": True, "handle": "fC", "name": "my_strategy.py", "size": 9876}, delay=5)
    page.click('[data-submit-act="pick-file"]')
    page.wait_for_selector('.upload-file-card', timeout=3000)
    page.evaluate("window.__MOCK_SUBMIT_DELAY__ = 280")
    before_cleared = page.evaluate("window.__MOCK_FILE_CLEARED__.length")
    page.click('#submitBtn')
    page.wait_for_timeout(40)
    check(page.locator('#submitBtn').is_disabled() and page.locator('#submitBtn').inner_text() == "正在校验并上传…",
          "上传中提交按钮禁用并显示正在进行文案")
    check(page.locator('#submitName').is_disabled() and page.locator('#sheet [data-act="close"]').is_disabled(),
          "上传中输入框与关闭按钮被禁用")
    page.evaluate("document.getElementById('sheetBackdrop').click()")
    page.evaluate("window.__handleBack()")
    check(page.locator('#sheet').is_visible(), "上传中点击遮罩或返回键不会关闭弹层")
    page.screenshot(path=os.path.join(SHOTS, "submit_04_busy_390.png"))
    page.wait_for_selector('#sheet', state='hidden', timeout=5000)
    check(page.locator('#toast').inner_text() == "提交成功，策略已进入评测队列" and 'show' in (page.locator('#toast').get_attribute('class') or ''),
          "文件提交成功显示队列提示")
    call = page.evaluate("window.__MOCK_SUBMIT_CALLS__.slice(-1)[0]")
    check(call["kind"] == "file" and call["handle"] == "fC" and call["name"] == "文件策略V1"
          and call["description"] == "一句话说明" and call["isPublic"] == "1" and call["csrf"] == "mockcsrf-real",
          "文件上传参数（名称/说明/公开/CSRF）正确", call)
    check('fC' in page.evaluate("window.__MOCK_FILE_CLEARED__") and len(page.evaluate("window.__MOCK_FILE_CLEARED__")) > before_cleared,
          "提交成功后释放已选文件句柄")
    page.wait_for_function("window.__app.state.session && window.__app.state.session.remaining === 9", timeout=5000)
    page.wait_for_function("document.querySelector('#contextBar .quota-figure b') && document.querySelector('#contextBar .quota-figure b').innerText === '9'", timeout=5000)
    check(page.evaluate("window.__app.state.mode") == "mine" and page.locator('#contextBar .quota-figure b').inner_text() == '9',
          "提交成功后刷新会话额度并回到我的策略")

    # ---- 粘贴代码提交成功 ----
    page.evaluate("window.__MOCK_SUBMIT_DELAY__ = 20")
    page.click('#contextBar [data-ctx="submit"]')
    page.wait_for_selector('#submitForm', timeout=3000)
    page.fill('#submitName', '粘贴策略')
    page.click('[data-submit-mode="paste"]')
    paste_code = "# 你好\nprint('ok')\n"
    page.fill('#submitCode', paste_code)
    page.click('#submitBtn')
    page.wait_for_selector('#sheet', state='hidden', timeout=5000)
    call = page.evaluate("window.__MOCK_SUBMIT_CALLS__.slice(-1)[0]")
    check(call["kind"] == "paste" and call["code"] == paste_code and call["name"] == "粘贴策略"
          and call["description"] == "" and call["isPublic"] == "0" and call["csrf"] == "mockcsrf-real",
          "粘贴代码提交参数正确（原样代码、默认不公开）", call)
    page.wait_for_function("window.__app.state.session && window.__app.state.session.remaining === 8", timeout=5000)
    check(page.evaluate("window.__app.state.session.remaining") == 8, "粘贴提交后再次刷新剩余额度")

    # ---- 上传失败：服务端错误、网络错误、表单保留 ----
    page.click('#contextBar [data-ctx="submit"]')
    page.wait_for_selector('#submitForm', timeout=3000)
    page.fill('#submitName', '失败测试策略')
    set_pick({"ok": True, "handle": "fD", "name": "retry_me.py", "size": 1024}, delay=5)
    page.click('[data-submit-act="pick-file"]')
    page.wait_for_selector('.upload-file-card', timeout=3000)
    page.evaluate("window.__MOCK_SUBMIT_FAIL__ = {status: 400, error: '策略名已存在。'} ")
    page.click('#submitBtn')
    page.wait_for_function("document.getElementById('submitError').textContent.length > 0", timeout=3000)
    check(page.locator('#submitError').inner_text() == "策略名已存在。"
          and not page.locator('#submitBtn').is_disabled()
          and page.locator('#submitBtn').inner_text() == "提交并排队"
          and not page.locator('#submitName').is_disabled()
          and page.locator('.upload-file-card').count() == 1,
          "服务端拒绝后在表单内显示错误并保留已填内容", page.locator('#submitError').inner_text())
    page.evaluate("window.__MOCK_SUBMIT_FAIL__ = {status: 0, error: '上传失败，请检查网络后重试'}")
    page.click('#submitBtn')
    page.wait_for_function("document.getElementById('submitError').textContent.indexOf('上传失败') >= 0", timeout=3000)
    check(page.locator('#submitError').inner_text() == "上传失败，请检查网络后重试" and not page.locator('#submitBtn').is_disabled(),
          "网络异常上传失败后恢复可操作状态")

    # ---- 登录失效 ----
    page.evaluate("window.__MOCK_SUBMIT_FAIL__ = {status: 401, error: '请先登录。'}")
    page.click('#submitBtn')
    page.wait_for_function("window.__app.state.user === null && window.__app.state.session === null", timeout=5000)
    check(page.evaluate("window.__app.state.user") is None and page.evaluate("window.__app.state.session") is None,
          "上传遇到 401 会清理本地会话并触发重新登录流程")
    page.wait_for_timeout(150)
    check(page.locator('#sheet').get_attribute('data-sheet-kind') != 'submit',
          "401 后关闭提交弹层，不保留忙碌状态")
    check(not errs, "已登录策略提交主流程无 JS 报错", errs)
    ctx.close()

    # ---- 额度用完 ----
    ctx2 = browser.new_context(viewport={"width": 390, "height": 844}, locale="zh-CN")
    ctx2.add_init_script(build_real_mock("豆包奶豆"))
    page2 = ctx2.new_page()
    errs2 = []
    page2.on("pageerror", lambda e: errs2.append(str(e)))
    page2.goto(url)
    page2.wait_for_timeout(750)
    page2.evaluate("window.__MOCK_QUOTA__.remaining = 0; window.__MOCK_QUOTA__.used = 10; window.__app.refreshSession()")
    page2.wait_for_function("window.__app.state.session && window.__app.state.session.remaining === 0", timeout=3000)
    page2.click('#contextBar [data-ctx="submit"]')
    page2.wait_for_selector('#submitForm', timeout=3000)
    check('今天还可以提交 0 次' in page2.locator('.submit-quota-line').inner_text(), "额度为 0 时提交弹层如实显示")
    page2.fill('#submitName', '额度测试')
    page2.click('[data-submit-mode="paste"]')
    page2.fill('#submitCode', 'print(1)')
    page2.click('#submitBtn')
    page2.wait_for_timeout(80)
    check(page2.locator('#submitError').inner_text() == "今日提交额度已用完，北京时间零点重置"
          and len(page2.evaluate("window.__MOCK_SUBMIT_CALLS__")) == 0,
          "今日额度用完时前端拦截提交并提示重置时间")
    check(not errs2, "额度用完流程无 JS 报错", errs2)
    ctx2.close()

    # ---- 未登录 ----
    ctx3 = browser.new_context(viewport={"width": 390, "height": 844}, locale="zh-CN")
    ctx3.add_init_script(build_real_mock(None))
    page3 = ctx3.new_page()
    errs3 = []
    page3.on("pageerror", lambda e: errs3.append(str(e)))
    page3.goto(url)
    page3.wait_for_timeout(750)
    check(page3.locator('#contextBar [data-ctx="submit"]').count() == 0, "未登录时不显示提交入口")
    page3.evaluate("window.__app.openSubmitSheet()")
    page3.wait_for_selector('#loginForm', timeout=3000)
    check(page3.locator('#submitForm').count() == 0, "未登录调用提交入口会转到登录表单")
    check(not errs3, "未登录流程无 JS 报错", errs3)
    ctx3.close()

    # ---- 320px 繁体窄屏 + 长文件名 ----
    ctx4 = browser.new_context(viewport={"width": 320, "height": 690}, locale="zh-TW")
    ctx4.add_init_script(build_real_mock("豆包奶豆"))
    page4 = ctx4.new_page()
    errs4 = []
    page4.on("pageerror", lambda e: errs4.append(str(e)))
    page4.goto(url)
    page4.wait_for_timeout(750)
    page4.click('#contextBar [data-ctx="submit"]')
    page4.wait_for_selector('#submitForm', timeout=3000)
    s2t_name = page4.evaluate("window.CarbonS2T.convert('策略名称')")
    s2t_public = page4.evaluate("window.CarbonS2T.convert('公开这份策略源码')")
    s2t_paste = page4.evaluate("window.CarbonS2T.convert('粘贴代码')")
    check(page4.locator('#sheet h2').inner_text() == page4.evaluate("window.CarbonS2T.convert('提交策略')")
          and s2t_name in page4.locator('#submitForm').inner_text()
          and s2t_public in page4.locator('#submitForm').inner_text()
          and s2t_paste in page4.locator('[data-submit-mode="paste"]').inner_text(),
          "繁体中文下提交弹层静态文案完整转换")
    page4.evaluate("window.__MOCK_PICK_RESULT__ = {ok:true, handle:'fLong', name:'这是一个特别特别长的策略文件名_用来检查窄屏布局是否会被撑破.py', size:9500000}; window.__MOCK_PICK_DELAY__ = 5")
    page4.click('[data-submit-act="pick-file"]')
    page4.wait_for_selector('.upload-file-card', timeout=3000)
    geo = page4.evaluate("""() => {
      const s = document.getElementById('sheet');
      const card = document.querySelector('.upload-file-card');
      const actions = document.querySelector('.upload-file-actions');
      return {
        sheetOver: s.scrollWidth - s.clientWidth,
        docOver: document.documentElement.scrollWidth - window.innerWidth,
        cardOver: card.scrollWidth - card.clientWidth,
        actionsRight: Math.round(actions.getBoundingClientRect().right - card.getBoundingClientRect().right)
      };
    }""")
    check(geo["sheetOver"] <= 0 and geo["docOver"] <= 0 and geo["cardOver"] <= 0 and geo["actionsRight"] <= 0,
          "320px 繁体窄屏下长文件名不撑破提交弹层与操作按钮", geo)
    page4.screenshot(path=os.path.join(SHOTS, "submit_05_trad_320.png"))
    check(not errs4, "320px 繁体提交流程无 JS 报错", errs4)
    ctx4.close()

    # ---- English ----
    ctx5 = browser.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=2, locale="en-US")
    ctx5.add_init_script(build_real_mock("豆包奶豆"))
    page5 = ctx5.new_page()
    errs5 = []
    page5.on("pageerror", lambda e: errs5.append(str(e)))
    page5.goto(url)
    page5.wait_for_timeout(750)
    page5.click('#accountBtn')
    page5.wait_for_selector('#sheet .sheet-actions .btn', timeout=3000)
    check(page5.locator('#sheet .sheet-actions .btn').first.inner_text().strip() == "Submit Strategy",
          "英文账号弹层显示 Submit Strategy")
    page5.locator('#sheet .sheet-actions .btn').first.click()
    page5.wait_for_selector('#submitForm', timeout=3000)
    check(page5.locator('#sheet h2').inner_text() == "Submit Strategy"
          and page5.locator('label[for="submitName"]').inner_text() == "Strategy name"
          and page5.locator('label[for="submitDesc"]').inner_text() == "Description Optional"
          and page5.locator('.submit-public-copy b').inner_text() == "Make this strategy open source",
          "英文提交表单标题、字段与开源说明翻译正确",
          (page5.locator('label[for="submitDesc"]').inner_text(), page5.locator('.submit-public-copy b').inner_text()))
    check('submissions left today' in page5.locator('.submit-quota-line').inner_text(),
          "英文剩余额度说明翻译正确", page5.locator('.submit-quota-line').inner_text())
    check(page5.locator('[data-submit-mode="file"]').inner_text() == "Upload file"
          and page5.locator('[data-submit-mode="paste"]').inner_text() == "Paste code"
          and "Choose .py strategy file" in page5.locator('.upload-picker').inner_text()
          and "PyTorch CPU supported" in page5.locator('.upload-picker').inner_text()
          and page5.locator('#submitBtn').inner_text() == "Submit & queue",
          "英文提交方式、选择文件与提交按钮翻译正确")
    page5.click('[data-submit-mode="paste"]')
    check(page5.locator('#submitCodeCount').inner_text() == "UTF-8 0 / 10,000,000 bytes (10 MB)",
          "英文粘贴字节计数初始文案翻译正确", page5.locator('#submitCodeCount').inner_text())
    page5.fill('#submitCode', "print('hi')")
    check(page5.locator('#submitCodeCount').inner_text() == "UTF-8 11 / 10,000,000 bytes (10 MB)",
          "英文粘贴字节计数动态更新翻译正确", page5.locator('#submitCodeCount').inner_text())
    page5.fill('#submitName', 'English Strategy')
    page5.screenshot(path=os.path.join(SHOTS, "submit_06_en_390.png"))
    page5.click('#submitBtn')
    page5.wait_for_selector('#sheet', state='hidden', timeout=5000)
    check(page5.locator('#toast').inner_text() == "Submitted. The strategy is now in the evaluation queue.",
          "英文提交成功提示翻译正确", page5.locator('#toast').inner_text())
    check(not errs5, "英文提交流程无 JS 报错", errs5)
    ctx5.close()



def run_ui_submit_games_test(browser, url):
    print("== N2. 三游戏提交：游戏选择/坦克车型/名称规则/microRTS 参数/英文窄屏 ==")

    ctx = browser.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=2, locale="zh-CN")
    ctx.add_init_script(build_real_mock("豆包奶豆"))
    page = ctx.new_page()
    errs = []
    page.on("pageerror", lambda e: errs.append(str(e)))
    page.goto(url)
    page.wait_for_timeout(750)

    # 默认跟随当前游戏页：Carbon
    page.click('#contextBar [data-ctx="submit"]')
    page.wait_for_selector('#submitForm', timeout=5000)
    check(page.locator('[data-submit-game]').count() == 3
          and page.locator('[data-submit-game="carbon"]').get_attribute('aria-pressed') == 'true'
          and not page.locator('#submitTankField').is_visible()
          and not page.locator('#submitMrHint').is_visible()
          and not page.locator('#submitNameCountWrap').is_visible(),
          "默认选中当前捕碳页，隐藏坦克与 microRTS 专属字段")

    # 切换到坦克：字段、车型参数与名称计数
    page.click('[data-submit-game="tanks"]')
    page.wait_for_timeout(60)
    check(page.locator('[data-submit-game="tanks"]').get_attribute('aria-pressed') == 'true'
          and page.locator('[data-submit-game="carbon"]').get_attribute('aria-pressed') == 'false'
          and page.locator('#submitTankField').is_visible()
          and not page.locator('#submitMrHint').is_visible()
          and page.locator('#submitNameCountWrap').is_visible(),
          "选择坦克混战显示初始车型与计数单位提示")
    check(page.locator('#submitTankType option').count() == 6
          and page.locator('#submitTankType').input_value() == 'cruiser'
          and page.locator('#submitTankSpec').inner_text() == "移速 120 · 转速 172°/秒 · 弹速 180 · 容量 6 发 · 血量 4",
          "坦克初始车型默认巡航型并展示官网参数", page.locator('#submitTankSpec').inner_text())
    page.select_option('#submitTankType', 'heavy')
    page.wait_for_timeout(40)
    check(page.locator('#submitTankSpec').inner_text() == "移速 96 · 转速 138°/秒 · 弹速 128 · 容量 5 发 · 血量 6"
          and '血量最高' in page.locator('#submitTankDesc').inner_text(),
          "切换重型后参数与说明同步更新",
          (page.locator('#submitTankSpec').inner_text(), page.locator('#submitTankDesc').inner_text()))
    page.fill('#submitName', '坦克策略一二三')
    check(page.locator('#submitNameCount').inner_text() == "14 / 12"
          and 'negative' in (page.locator('#submitNameCountWrap').get_attribute('class') or ''),
          "坦克名称计数单位实时更新（中文占 2）", page.locator('#submitNameCount').inner_text())
    page.fill('#submitName', '重装坦克')
    check(page.locator('#submitNameCount').inner_text() == "8 / 12"
          and 'negative' not in (page.locator('#submitNameCountWrap').get_attribute('class') or ''),
          "合规坦克名称计数不超限")

    # 坦克名称校验
    page.fill('#submitName', 'A')
    page.click('#submitBtn')
    page.wait_for_timeout(60)
    check(page.locator('#submitError').inner_text() == "策略名称至少需要 2 个字符",
          "坦克名称过短被拦截", page.locator('#submitError').inner_text())
    page.fill('#submitName', '坦克@')
    page.click('#submitBtn')
    page.wait_for_timeout(60)
    check(page.locator('#submitError').inner_text() == "请使用中英文、数字、空格、点、下划线或短横线。",
          "坦克名称非法字符被拦截", page.locator('#submitError').inner_text())
    page.fill('#submitName', '坦克策略一二三')
    page.click('#submitBtn')
    page.wait_for_timeout(60)
    check(page.locator('#submitError').inner_text() == "策略名最多 12 个计数单位，中文占 2。",
          "坦克名称超过 12 计数单位被拦截", page.locator('#submitError').inner_text())
    page.fill('#submitName', '重装坦克')
    page.click('#submitBtn')
    page.wait_for_timeout(60)
    check(page.locator('#submitError').inner_text() == "请选择非空 .py 策略文件",
          "坦克名称合规后继续校验文件")
    check(len(page.evaluate("window.__MOCK_SUBMIT_CALLS__")) == 0, "坦克名称校验失败时不调用原生上传")

    # 坦克粘贴代码提交
    page.click('[data-submit-mode="paste"]')
    check('submission.py' in page.locator('#submitPasteHint').inner_text(),
          "坦克粘贴模式仍按 submission.py 提交")
    page.fill('#submitCode', "def agent(observation, configuration):\n    return {}\n")
    page.evaluate("window.__MOCK_SUBMIT_DELAY__ = 20")
    page.click('#submitBtn')
    page.wait_for_selector('#sheet', state='hidden', timeout=5000)
    call = page.evaluate("window.__MOCK_SUBMIT_CALLS__.slice(-1)[0]")
    check(call["kind"] == "paste" and call["game"] == "tanks" and call["tankType"] == "heavy"
          and call["name"] == "重装坦克" and call["isPublic"] == "0",
          "坦克提交携带 game=tanks、tank_type 与规范化名称", call)
    page.wait_for_function("window.__app.state.mode === 'mine' && window.__app.state.tab === 'tanks' && window.__app.state.session && window.__app.state.session.remaining === 9", timeout=5000)
    check(page.locator('#gameTabs .game-tab.active').get_attribute('data-tab') == 'tanks',
          "坦克提交成功后自动切到坦克混战的我的策略")

    # 坦克文件上传 + 全角“Tank－甲”NFKC 规范化 + 公开 + 侦察型
    page.click('#contextBar [data-ctx="submit"]')
    page.wait_for_selector('#submitForm', timeout=3000)
    page.select_option('#submitTankType', 'scout')
    page.fill('#submitName', 'Ｔａｎｋ－甲')
    check(page.locator('#submitNameCount').inner_text() == "7 / 12",
          "坦克名称按键位规范化后计数", page.locator('#submitNameCount').inner_text())
    page.check('#submitPublic')
    page.evaluate("window.__MOCK_PICK_RESULT__ = {ok:true, handle:'ft1', name:'tank_agent.py', size:2048}; window.__MOCK_PICK_DELAY__ = 5")
    page.click('[data-submit-act="pick-file"]')
    page.wait_for_selector('.upload-file-card', timeout=3000)
    page.evaluate("window.__MOCK_SUBMIT_DELAY__ = 20")
    page.click('#submitBtn')
    page.wait_for_selector('#sheet', state='hidden', timeout=5000)
    call = page.evaluate("window.__MOCK_SUBMIT_CALLS__.slice(-1)[0]")
    check(call["kind"] == "file" and call["handle"] == "ft1" and call["game"] == "tanks"
          and call["tankType"] == "scout" and call["name"] == "Tank-甲" and call["isPublic"] == "1",
          "坦克文件上传携带规范化名称、侦察型与公开选项", call)
    page.wait_for_function("window.__app.state.session && window.__app.state.session.remaining === 8", timeout=5000)

    # 从坦克页打开，可改选 microRTS；提交后切回 microRTS
    page.click('#contextBar [data-ctx="submit"]')
    page.wait_for_selector('#submitForm', timeout=3000)
    check(page.locator('[data-submit-game="tanks"]').get_attribute('aria-pressed') == 'true',
          "从坦克页再次打开时默认选中坦克混战")
    page.click('[data-submit-game="mr"]')
    page.wait_for_timeout(60)
    check(page.locator('[data-submit-game="mr"]').get_attribute('aria-pressed') == 'true'
          and not page.locator('#submitTankField').is_visible()
          and page.locator('#submitMrHint').is_visible()
          and not page.locator('#submitNameCountWrap').is_visible(),
          "选择 microRTS 显示入口函数提示并隐藏坦克/计数提示")
    page.click('[data-submit-mode="paste"]')
    check('agent.py' in page.locator('#submitPasteHint').inner_text(),
          "microRTS 粘贴模式按 agent.py 提交", page.locator('#submitPasteHint').inner_text())
    page.fill('#submitName', 'MR Agent')
    page.fill('#submitCode', "def agent(observation, configuration):\n    return {}\n")
    page.evaluate("window.__MOCK_SUBMIT_DELAY__ = 20")
    page.click('#submitBtn')
    page.wait_for_selector('#sheet', state='hidden', timeout=5000)
    call = page.evaluate("window.__MOCK_SUBMIT_CALLS__.slice(-1)[0]")
    check(call["kind"] == "paste" and call["game"] == "microrts" and call["tankType"] == ""
          and call["name"] == "MR Agent" and call["isPublic"] == "0",
          "microRTS 提交映射为 game=microrts 且不带坦克型号", call)
    page.wait_for_function("window.__app.state.mode === 'mine' && window.__app.state.tab === 'mr' && window.__app.state.session && window.__app.state.session.remaining === 7", timeout=5000)
    check(page.locator('#gameTabs .game-tab.active').get_attribute('data-tab') == 'mr',
          "microRTS 提交成功后自动切到 microRTS 的我的策略")

    # 从 microRTS 页打开，切回捕碳
    page.click('#contextBar [data-ctx="submit"]')
    page.wait_for_selector('#submitForm', timeout=3000)
    check(page.locator('[data-submit-game="mr"]').get_attribute('aria-pressed') == 'true',
          "从 microRTS 页再次打开时默认选中 microRTS")
    page.click('[data-submit-game="carbon"]')
    page.wait_for_timeout(60)
    check(page.locator('[data-submit-game="carbon"]').get_attribute('aria-pressed') == 'true'
          and not page.locator('#submitTankField').is_visible()
          and not page.locator('#submitMrHint').is_visible(),
          "切回捕碳后隐藏其他游戏专属字段")
    page.click('[data-submit-mode="paste"]')
    check('submission.py' in page.locator('#submitPasteHint').inner_text(),
          "切回捕碳后按 submission.py 提交")
    page.evaluate("window.__handleBack()")
    page.wait_for_selector('#sheet', state='hidden', timeout=3000)
    check(not errs, "三游戏提交流程无 JS 报错", errs)
    ctx.close()

    # 英文 + 320px 窄屏：坦克表单完整翻译且不溢出
    ctx2 = browser.new_context(viewport={"width": 320, "height": 700}, device_scale_factor=2, locale="en-US")
    ctx2.add_init_script(build_real_mock("豆包奶豆"))
    page2 = ctx2.new_page()
    errs2 = []
    page2.on("pageerror", lambda e: errs2.append(str(e)))
    page2.goto(url)
    page2.wait_for_timeout(750)
    page2.click('#contextBar [data-ctx="submit"]')
    page2.wait_for_selector('#submitForm', timeout=3000)
    page2.click('[data-submit-game="tanks"]')
    page2.wait_for_timeout(60)
    sheet_text = page2.locator('#submitForm').inner_text()
    check(page2.locator('#submitGameLabel').inner_text() == "Choose a game"
          and page2.locator('[data-submit-game="tanks"]').inner_text() == "Tank Battle"
          and page2.locator('label[for="submitTankType"]').inner_text() == "Starting tank type"
          and page2.locator('#submitTankType option').first.inner_text() == "Cruiser · 4 HP"
          and page2.locator('#submitTankSpec').inner_text() == "Move 120 · Turn 172°/s · Bullet 180 · Ammo 6 · HP 4"
          and 'Chinese count as 2, others 1' in sheet_text,
          "英文坦克提交表单的字段、车型与参数翻译正确",
          (page2.locator('#submitGameLabel').inner_text(), page2.locator('#submitTankType option').first.inner_text(),
           page2.locator('#submitTankSpec').inner_text()))
    page2.click('[data-submit-mode="paste"]')
    check('Submitted as submission.py' in page2.locator('#submitPasteHint').inner_text(),
          "英文坦克粘贴提示翻译正确", page2.locator('#submitPasteHint').inner_text())
    geo = page2.evaluate("""() => {
      const s = document.getElementById('sheet');
      return {sheetOver: s.scrollWidth - s.clientWidth,
              docOver: document.documentElement.scrollWidth - window.innerWidth};
    }""")
    check(geo["sheetOver"] <= 0 and geo["docOver"] <= 0,
          "320px 英文坦克提交表单无横向溢出", geo)
    page2.screenshot(path=os.path.join(SHOTS, "submit_07_games_tanks_320_en.png"))
    check(not errs2, "英文 320px 坦克提交流程无 JS 报错", errs2)
    ctx2.close()


def run_ui_app_update_test(browser, url):
    print("== N. GitHub 更新 ==")
    ctx = browser.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=2,
                              is_mobile=True, has_touch=True, locale="zh-CN", color_scheme="dark")
    ctx.add_init_script(build_real_mock("豆包奶豆"))
    page = ctx.new_page()
    errs = []
    page.on("pageerror", lambda e: errs.append(str(e)))
    page.goto(url)
    page.wait_for_timeout(850)

    check(page.evaluate("window.__MOCK_UPDATE_CALLS__.check") == 1,
          "启动约 600ms 后自动检查一次 GitHub Release", page.evaluate("window.__MOCK_UPDATE_CALLS__"))
    check(page.evaluate("window.__app.updateState.status") == "latest" and page.locator('#sheet').is_hidden(),
          "无新版本时静默记录已是最新，不弹更新面板", page.evaluate("window.__app.updateState.status"))

    page.click('#settingsBtn')
    page.wait_for_timeout(150)
    row_text = page.locator('#sheet .update-row').inner_text()
    check('GitHub 更新' in row_text and ('已是最新版本 v' + APP_VERSION) in row_text and page.locator('#settingsUpdateBtn').inner_text() == '检查更新',
          "设置面板关于区域显示 GitHub 更新状态与当前版本", row_text)
    page.click('#settingsUpdateBtn')
    page.wait_for_timeout(100)
    check(page.evaluate("window.__MOCK_UPDATE_CALLS__.check") == 2
          and page.evaluate("window.__app.updateState.status") == "latest"
          and page.locator('#toast').inner_text() == '已是最新版本',
          "设置内手动检查更新：已是最新时提示并保持最新状态",
          (page.evaluate("window.__MOCK_UPDATE_CALLS__"), page.locator('#toast').inner_text()))
    page.screenshot(path=os.path.join(SHOTS, "update_01_settings_latest.png"))

    page.evaluate("""() => {
      window.__MOCK_UPDATE_RESULT__ = {
        ok: true, currentVersion: window.__MOCK_APP_VERSION__, latestVersion: '1.0.23', tagName: 'v1.0.23',
        hasUpdate: true, apkSize: 2097152,
        htmlUrl: 'https://github.com/weiherty/carbon-board/releases/tag/v1.0.23',
        notes: '• 支持 Android 17（API 37）\\n• 新增 GitHub Release 应用内更新与安装',
        publishedAt: '2026-12-30T00:00:00Z'
      };
      window.__MOCK_INSTALL_RESULT__ = {ok: true, installer: true};
    }""")
    page.click('#settingsUpdateBtn')
    page.wait_for_selector('#sheet[data-sheet-kind="update"] .update-versions', timeout=3000)
    page.wait_for_timeout(80)
    sheet_text = page.locator('#sheetContent').inner_text()
    check('发现新版本' in sheet_text and ('v' + APP_VERSION) in sheet_text and 'v1.0.23' in sheet_text
          and '支持 Android 17（API 37）' in sheet_text and '2.0 MB' in sheet_text
          and page.locator('#updateSheetPrimary').inner_text() == '下载并安装',
          "发现新版本后弹出更新说明面板", sheet_text[:320])
    page.screenshot(path=os.path.join(SHOTS, "update_02_available.png"))

    page.locator('#sheet .sheet-actions [data-act="close"]').click()
    page.wait_for_timeout(80)
    page.click('#settingsBtn')
    page.wait_for_timeout(100)
    check('发现新版本 v1.0.23' in page.locator('#sheet .update-row').inner_text()
          and page.locator('#settingsUpdateBtn').inner_text() == '查看更新',
          "关闭更新弹层后设置页显示发现新版本与查看更新入口", page.locator('#sheet .update-row').inner_text())
    page.click('#settingsUpdateBtn')
    page.wait_for_selector('#sheet[data-sheet-kind="update"] .update-versions', timeout=3000)
    page.wait_for_timeout(60)

    page.click('#updateSheetPrimary')
    page.wait_for_timeout(500)
    calls_after_download = page.evaluate("window.__MOCK_UPDATE_CALLS__")
    check(calls_after_download["download"] == 1 and calls_after_download["install"] == 1
          and page.evaluate("window.__app.updateState.status") == "install_prompted"
          and page.locator('#updateSheetPrimary').inner_text() == '重新安装'
          and '已调起系统安装器' in page.locator('#updateSheetStatus').inner_text(),
          "点击下载并安装：进度回调后自动调起系统安装器", (calls_after_download, page.locator('#updateSheetStatus').inner_text()))
    check(page.locator('#updateSheetProgress').is_hidden(), "安装阶段隐藏下载进度条")
    page.screenshot(path=os.path.join(SHOTS, "update_03_install_prompted.png"))

    page.evaluate("window.__MOCK_INSTALL_RESULT__ = {ok: false, code: 'permission_required', message: '请允许安装未知应用'}")
    page.click('#updateSheetPrimary')
    page.wait_for_timeout(120)
    check(page.evaluate("window.__app.updateState.status") == "permission_required"
          and page.locator('#updateSheetPrimary').inner_text() == '去授权'
          and '允许本应用安装未知应用' in page.locator('#updateSheetStatus').inner_text(),
          "首次安装被未知来源权限拦截：显示去授权并保持弹层",
          page.locator('#updateSheetStatus').inner_text())
    check(page.locator('#toast').inner_text() == '请在系统设置中允许安装未知应用', "去授权时提示允许安装未知应用")
    page.screenshot(path=os.path.join(SHOTS, "update_04_permission.png"))
    page.evaluate("window.__nativeUpdateEvent('installer')")
    page.wait_for_timeout(60)
    check(page.evaluate("window.__app.updateState.status") == "install_prompted",
          "授权返回后原生事件自动恢复为安装已调起状态", page.evaluate("window.__app.updateState.status"))

    page.locator('#sheet .sheet-actions [data-act="close"]').click()
    page.wait_for_timeout(100)
    page.click('#settingsBtn')
    page.wait_for_timeout(100)
    check('已调起系统安装器' in page.locator('#sheet .update-row').inner_text()
          and page.locator('#settingsUpdateBtn').inner_text() == '重新安装',
          "关闭更新弹层后设置页保留可重新安装入口", page.locator('#sheet .update-row').inner_text())

    # 下载失败 -> 重试下载
    page.evaluate("""() => {
      Object.assign(window.__app.updateState, {status: 'idle', info: null, progress: -1, errorCode: '', errorMessage: '', retryAction: 'check'});
      window.__app.openSettingsSheet();
      window.__MOCK_UPDATE_RESULT__ = {
        ok: true, currentVersion: window.__MOCK_APP_VERSION__, latestVersion: '1.0.24', tagName: 'v1.0.24',
        hasUpdate: true, apkSize: 2097152, htmlUrl: 'https://github.com/weiherty/carbon-board/releases/latest',
        notes: '修复问题', publishedAt: ''
      };
      window.__MOCK_DOWNLOAD_RESULT__ = {ok: false, code: 'download_failed', message: '网络中断'};
      window.__MOCK_INSTALL_RESULT__ = {ok: true, installer: true};
    }""")
    page.click('#settingsUpdateBtn')
    page.wait_for_selector('#sheet[data-sheet-kind="update"] #updateSheetPrimary', timeout=3000)
    page.wait_for_timeout(60)
    page.click('#updateSheetPrimary')
    page.wait_for_timeout(160)
    check(page.evaluate("window.__app.updateState.status") == "error"
          and page.evaluate("window.__app.updateState.errorCode") == "download_failed"
          and page.locator('#updateSheetPrimary').inner_text() == '重试'
          and '下载更新失败' in page.locator('#updateSheetStatus').inner_text(),
          "下载失败时显示错误并可重试", page.locator('#updateSheetStatus').inner_text())
    page.evaluate("window.__MOCK_DOWNLOAD_RESULT__ = null")
    before_retry = page.evaluate("window.__MOCK_UPDATE_CALLS__")
    page.click('#updateSheetPrimary')
    page.wait_for_timeout(450)
    after_retry = page.evaluate("window.__MOCK_UPDATE_CALLS__")
    check(after_retry["download"] == before_retry["download"] + 1 and after_retry["install"] == before_retry["install"] + 1
          and page.evaluate("window.__app.updateState.status") == "install_prompted",
          "下载失败后重试直接重新下载并进入安装，不重复检查", (before_retry, after_retry))
    page.locator('#sheet .sheet-actions [data-act="close"]').click()
    page.wait_for_timeout(80)

    # 检查更新失败 -> 重试检查
    page.evaluate("""() => {
      Object.assign(window.__app.updateState, {status: 'idle', info: null, progress: -1, errorCode: '', errorMessage: '', retryAction: 'check'});
      window.__app.openSettingsSheet();
      window.__MOCK_UPDATE_RESULT__ = {ok: false, code: 'network', message: '网络连接失败'};
    }""")
    page.click('#settingsUpdateBtn')
    page.wait_for_timeout(100)
    check(page.evaluate("window.__app.updateState.status") == "error"
          and '检查更新失败' in page.locator('#sheet .update-row').inner_text()
          and page.locator('#settingsUpdateBtn').inner_text() == '重试',
          "检查更新失败时显示错误与重试按钮", page.locator('#sheet .update-row').inner_text())
    page.evaluate("""window.__MOCK_UPDATE_RESULT__ = {ok: true, currentVersion: window.__MOCK_APP_VERSION__, latestVersion: window.__MOCK_APP_VERSION__, tagName: 'v' + window.__MOCK_APP_VERSION__, hasUpdate: false, apkSize: 0, htmlUrl: '', notes: '', publishedAt: ''};""")
    page.click('#settingsUpdateBtn')
    page.wait_for_timeout(100)
    check(page.evaluate("window.__app.updateState.status") == "latest"
          and page.locator('#settingsUpdateBtn').inner_text() == '检查更新',
          "检查失败后重试可恢复为已是最新", page.evaluate("window.__app.updateState.status"))
    check(not errs, "中文 GitHub 更新流程无 JS 报错", errs)
    ctx.close()

    # ---- English ----
    ctx_en = browser.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=2,
                                 locale="en-US", color_scheme="dark")
    ctx_en.add_init_script(build_real_mock("豆包奶豆"))
    p_en = ctx_en.new_page()
    errs_en = []
    p_en.on("pageerror", lambda e: errs_en.append(str(e)))
    p_en.goto(url)
    p_en.wait_for_timeout(850)
    p_en.evaluate("""() => {
      window.__MOCK_UPDATE_RESULT__ = {
        ok: true, currentVersion: window.__MOCK_APP_VERSION__, latestVersion: '1.0.23', tagName: 'v1.0.23',
        hasUpdate: true, apkSize: 2097152, htmlUrl: 'https://github.com/weiherty/carbon-board/releases/latest',
        notes: 'Android 17 support and in-app updates', publishedAt: '2026-12-30T00:00:00Z'
      };
    }""")
    p_en.click('#settingsBtn')
    p_en.wait_for_timeout(120)
    p_en.click('#settingsUpdateBtn')
    p_en.wait_for_selector('#sheet[data-sheet-kind="update"] .update-versions', timeout=3000)
    p_en.wait_for_timeout(80)
    en_text = p_en.locator('#sheetContent').inner_text()
    check('New Version Available' in en_text and 'Current version' in en_text and 'Latest version' in en_text
          and "What's New" in en_text and p_en.locator('#updateSheetPrimary').inner_text() == 'Download & Install'
          and 'New version v1.0.23 · 2.0 MB' in p_en.locator('#updateSheetStatus').inner_text(),
          "英文更新面板、版本标签、更新内容与按钮翻译正确", en_text[:320])
    p_en.screenshot(path=os.path.join(SHOTS, "update_05_en.png"))
    check(not errs_en, "英文更新流程无 JS 报错", errs_en)
    ctx_en.close()

    # ---- Traditional Chinese 320 ----
    ctx_tw = browser.new_context(viewport={"width": 320, "height": 700}, device_scale_factor=2,
                                 locale="zh-TW", color_scheme="dark")
    ctx_tw.add_init_script(build_real_mock("豆包奶豆"))
    p_tw = ctx_tw.new_page()
    errs_tw = []
    p_tw.on("pageerror", lambda e: errs_tw.append(str(e)))
    p_tw.goto(url)
    p_tw.wait_for_timeout(850)
    p_tw.evaluate("""() => {
      window.__MOCK_UPDATE_RESULT__ = {
        ok: true, currentVersion: window.__MOCK_APP_VERSION__, latestVersion: '1.0.23', tagName: 'v1.0.23',
        hasUpdate: true, apkSize: 2097152, htmlUrl: 'https://github.com/weiherty/carbon-board/releases/latest',
        notes: '• 支援 Android 17（API 37）\\n• 新增 GitHub Release 應用內更新與安裝流程，並在設定頁顯示目前版本與最新版本',
        publishedAt: '2026-12-30T00:00:00Z'
      };
    }""")
    p_tw.click('#settingsBtn')
    p_tw.wait_for_timeout(150)
    over_settings = p_tw.evaluate("""() => {
      const s = document.getElementById('sheet');
      const row = document.querySelector('.update-row');
      const btn = document.getElementById('settingsUpdateBtn');
      return {sheet: s.scrollWidth - s.clientWidth, row: row.scrollWidth - row.clientWidth,
              btnRight: Math.round(btn.getBoundingClientRect().right - row.getBoundingClientRect().right)};
    }""")
    check(over_settings["sheet"] <= 0 and over_settings["row"] <= 0 and over_settings["btnRight"] <= 0,
          "320px 繁中设置页更新行不溢出", over_settings)
    p_tw.click('#settingsUpdateBtn')
    p_tw.wait_for_selector('#sheet[data-sheet-kind="update"] .update-versions', timeout=3000)
    p_tw.wait_for_timeout(80)
    tw_text = p_tw.locator('#sheetContent').inner_text()
    over_update = p_tw.evaluate("""() => {
      const s = document.getElementById('sheet');
      const card = document.querySelector('.update-versions');
      const notes = document.querySelector('.update-notes p');
      return {sheet: s.scrollWidth - s.clientWidth,
              doc: Math.max(document.documentElement.scrollWidth, document.body.scrollWidth) - window.innerWidth,
              card: card.scrollWidth - card.clientWidth,
              notes: notes ? notes.scrollWidth - notes.clientWidth : 0};
    }""")
    check('發現新版本' in tw_text and '目前版本' in tw_text and '最新版本' in tw_text
          and '更新內容' in tw_text and p_tw.locator('#updateSheetPrimary').inner_text() == '下載並安裝',
          "繁中更新面板静态与动态文案转换正确", tw_text[:260])
    check(over_update["sheet"] <= 0 and over_update["doc"] <= 0 and over_update["card"] <= 0 and over_update["notes"] <= 0,
          "320px 繁中更新面板与长更新说明不撑破布局", over_update)
    p_tw.screenshot(path=os.path.join(SHOTS, "update_06_tw_320.png"))
    check(not errs_tw, "繁中 320px 更新流程无 JS 报错", errs_tw)
    ctx_tw.close()


def run_ui_update_extras_test(browser, url):
    print("== N2. 更新增强、跳过版本与横屏适配 ==")
    # ---- 1. 跳过此版本 + GitHub 链接 ----
    ctx = browser.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=2,
                              locale="zh-CN", color_scheme="dark")
    ctx.add_init_script(build_real_mock("豆包奶豆"))
    ctx.add_init_script("""
      window.__MOCK_UPDATE_RESULT__ = {
        ok: true, currentVersion: window.__MOCK_APP_VERSION__, latestVersion: '1.0.23', tagName: 'v1.0.23',
        hasUpdate: true, apkSize: 2097152,
        htmlUrl: 'https://github.com/weiherty/carbon-board/releases/tag/v1.0.23',
        notes: '修复返回键与证书校验', publishedAt: '2026-12-30T00:00:00Z'
      };
    """)
    page = ctx.new_page()
    errs = []
    page.on("pageerror", lambda e: errs.append(str(e)))
    page.goto(url)
    page.wait_for_timeout(850)
    check(page.evaluate("window.__app.updateState.status") == "available"
          and page.locator('#sheet').is_visible()
          and page.locator('#sheet [data-value="open-update-page"]').inner_text() == '在 GitHub 查看'
          and page.locator('#sheet [data-value="skip-update"]').inner_text() == '跳过此版本',
          "自动检查有新版本时显示 GitHub 查看与跳过此版本按钮")
    page.locator('#sheet [data-value="skip-update"]').click()
    page.wait_for_timeout(100)
    check(page.locator('#sheet').is_hidden()
          and page.locator('#toast').inner_text() == '已跳过此版本'
          and page.evaluate("localStorage.getItem('cl_skipped_update_v1')") == '1.0.23',
          "跳过此版本会关闭弹层、提示并持久化版本号",
          page.locator('#toast').inner_text())
    page.reload()
    page.wait_for_timeout(850)
    check(page.evaluate("window.__MOCK_UPDATE_CALLS__.check") == 1
          and page.evaluate("window.__app.updateState.status") == "available"
          and page.evaluate("window.__app.updateState.skipped") is True
          and page.locator('#sheet').is_hidden(),
          "重启后自动检查仍识别已跳过版本且不再自动弹窗",
          page.evaluate("[window.__MOCK_UPDATE_CALLS__, window.__app.updateState.status]"))
    page.click('#settingsBtn')
    page.wait_for_timeout(120)
    page.click('#settingsUpdateBtn')
    page.wait_for_selector('#sheet[data-sheet-kind="update"]', timeout=3000)
    page.wait_for_timeout(80)
    page.locator('#sheet [data-value="open-update-page"]').click()
    page.wait_for_timeout(60)
    check(any('releases/tag/v1.0.23' in u for u in page.evaluate("window.__MOCK_OPEN_URLS__")),
          "在 GitHub 查看会调用原生 openUrl 打开 Release 页面",
          page.evaluate("window.__MOCK_OPEN_URLS__"))
    page.locator('#sheet .sheet-close').click()
    page.wait_for_timeout(60)
    check(not errs, "跳过版本与 GitHub 链接流程无 JS 报错", errs)
    ctx.close()

    # ---- 2. 已下载 APK 恢复：直接安装，不重复下载 ----
    ctx = browser.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=2,
                              locale="zh-CN", color_scheme="dark")
    ctx.add_init_script(build_real_mock("豆包奶豆"))
    ctx.add_init_script("""
      window.__MOCK_UPDATE_RESULT__ = {
        ok: true, currentVersion: window.__MOCK_APP_VERSION__, latestVersion: '1.0.23', tagName: 'v1.0.23',
        hasUpdate: true, apkSize: 2097152, downloaded: true, downloadedVersion: '1.0.23',
        downloadedSize: 2097152, htmlUrl: 'https://github.com/weiherty/carbon-board/releases/tag/v1.0.23',
        notes: '已下载完成', publishedAt: '2026-12-30T00:00:00Z'
      };
      window.__MOCK_INSTALL_RESULT__ = {ok: true, installer: true};
    """)
    page = ctx.new_page()
    errs = []
    page.on("pageerror", lambda e: errs.append(str(e)))
    page.goto(url)
    page.wait_for_timeout(850)
    check(page.evaluate("window.__app.updateState.status") == "ready"
          and page.evaluate("window.__app.updateState.progress") == 100
          and page.evaluate("window.__app.updateState.retryAction") == "install"
          and page.locator('#sheet').is_visible()
          and page.locator('#updateSheetPrimary').inner_text() == '安装更新',
          "启动检查发现已下载新版 APK 时直接进入可安装状态",
          page.evaluate("[window.__app.updateState.status, window.__app.updateState.progress]"))
    page.click('#updateSheetPrimary')
    page.wait_for_timeout(160)
    calls = page.evaluate("window.__MOCK_UPDATE_CALLS__")
    check(calls["download"] == 0 and calls["install"] == 1
          and page.evaluate("window.__app.updateState.status") == "install_prompted",
          "已下载 APK 点击安装只调起安装器，不重复下载", calls)
    check(not errs, "已下载恢复流程无 JS 报错", errs)
    ctx.close()

    # ---- 3. 安装包校验失败 -> 重试改为重新下载 ----
    ctx = browser.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=2,
                              locale="zh-CN", color_scheme="dark")
    ctx.add_init_script(build_real_mock("豆包奶豆"))
    page = ctx.new_page()
    errs = []
    page.on("pageerror", lambda e: errs.append(str(e)))
    page.goto(url)
    page.wait_for_timeout(850)
    page.evaluate("""() => {
      window.__MOCK_UPDATE_RESULT__ = {
        ok: true, currentVersion: window.__MOCK_APP_VERSION__, latestVersion: '1.0.23', tagName: 'v1.0.23',
        hasUpdate: true, apkSize: 2097152, htmlUrl: 'https://github.com/weiherty/carbon-board/releases/tag/v1.0.23',
        notes: '校验测试', publishedAt: ''
      };
      window.__MOCK_INSTALL_RESULT__ = {ok: false, code: 'invalid_apk', message: '安装包校验失败'};
    }""")
    page.click('#settingsBtn')
    page.wait_for_timeout(120)
    page.click('#settingsUpdateBtn')
    page.wait_for_selector('#sheet[data-sheet-kind="update"] #updateSheetPrimary', timeout=3000)
    page.wait_for_timeout(60)
    page.click('#updateSheetPrimary')
    page.wait_for_timeout(500)
    check(page.evaluate("window.__app.updateState.status") == "error"
          and page.evaluate("window.__app.updateState.errorCode") == "invalid_apk"
          and page.evaluate("window.__app.updateState.retryAction") == "download"
          and page.locator('#updateSheetPrimary').inner_text() == '重试'
          and '校验失败' in page.locator('#updateSheetStatus').inner_text(),
          "安装包校验失败时提示错误且重试动作回退为重新下载",
          page.evaluate("[window.__app.updateState.errorCode, window.__app.updateState.retryAction]"))
    page.evaluate("window.__MOCK_INSTALL_RESULT__ = {ok: true, installer: true}")
    before = page.evaluate("window.__MOCK_UPDATE_CALLS__")
    page.click('#updateSheetPrimary')
    page.wait_for_timeout(550)
    after = page.evaluate("window.__MOCK_UPDATE_CALLS__")
    check(after["download"] == before["download"] + 1 and after["install"] == before["install"] + 1
          and page.evaluate("window.__app.updateState.status") == "install_prompted",
          "校验失败后点击重试会重新下载并安装", (before, after))
    check(not errs, "校验失败重试流程无 JS 报错", errs)
    ctx.close()

    # ---- 4. 大屏横屏 / 手机横屏布局 ----
    for label, vw, vh, is_large in [("1024x768 大屏横屏", 1024, 768, True), ("844x390 手机横屏", 844, 390, False)]:
        ctx = browser.new_context(viewport={"width": vw, "height": vh}, locale="zh-CN", color_scheme="dark")
        ctx.add_init_script(build_real_mock("豆包奶豆"))
        ctx.add_init_script("""
          window.__MOCK_UPDATE_RESULT__ = {
            ok: true, currentVersion: window.__MOCK_APP_VERSION__, latestVersion: '1.0.23', tagName: 'v1.0.23',
            hasUpdate: true, apkSize: 2097152, htmlUrl: 'https://github.com/weiherty/carbon-board/releases/tag/v1.0.23',
            notes: '横屏设备布局与更新弹层测试', publishedAt: '2026-12-30T00:00:00Z'
          };
        """)
        page = ctx.new_page()
        errs = []
        page.on("pageerror", lambda e: errs.append(str(e)))
        page.goto(url)
        page.wait_for_timeout(850)
        layout = page.evaluate("""() => {
          const s = document.getElementById('sheet');
          const app = document.querySelector('.app');
          const r = s.getBoundingClientRect();
          return {
            docOverflow: Math.max(document.documentElement.scrollWidth, document.body.scrollWidth) - window.innerWidth,
            sheetOverflow: s.scrollWidth - s.clientWidth,
            sheetHeight: Math.round(r.height), innerHeight: window.innerHeight,
            sheetWidth: Math.round(r.width), appWidth: Math.round(app.getBoundingClientRect().width)
          };
        }""")
        check(layout["docOverflow"] <= 1 and layout["sheetOverflow"] <= 0
              and layout["sheetHeight"] <= layout["innerHeight"] + 1
              and layout["sheetWidth"] <= vw,
              f"{label} 页面与更新弹层无横向溢出、弹层不超出视口",
              layout)
        if is_large:
            two_col = page.evaluate("""() => {
              const l = document.querySelector('#contextBar').getBoundingClientRect();
              const r = document.querySelector('#listHead').getBoundingClientRect();
              const cards = [...document.querySelectorAll('#list .card')].slice(0, 2).map(c => Math.round(c.getBoundingClientRect().left));
              return {sideBySide: r.left > l.right + 8, cardCols: cards.length === 2 && Math.abs(cards[0] - cards[1]) > 50};
            }""")
            check(layout["appWidth"] <= 1120 and layout["appWidth"] >= 960 and two_col["sideBySide"] and two_col["cardCols"],
                  "大屏横屏主容器宽屏化、左右两栏且策略卡双列", (layout["appWidth"], two_col))
        page.locator('#sheet [data-value="open-update-page"]').scroll_into_view_if_needed()
        page.wait_for_timeout(60)
        btn_layout = page.evaluate("""() => {
          const s = document.getElementById('sheet');
          const b = document.querySelector('#sheet [data-value="open-update-page"]');
          const sr = s.getBoundingClientRect(), br = b.getBoundingClientRect();
          return {inside: br.left >= sr.left - 1 && br.right <= sr.right + 1 && br.top >= sr.top - 1 && br.bottom <= sr.bottom + 1,
                  inViewport: br.top >= 0 && br.bottom <= window.innerHeight};
        }""")
        check(btn_layout["inside"] and btn_layout["inViewport"],
              f"{label} 更新弹层可滚动到操作按钮且按钮完整可见", btn_layout)
        page.locator('#sheet [data-value="open-update-page"]').click()
        page.wait_for_timeout(60)
        check(any('releases/tag/v1.0.23' in u for u in page.evaluate("window.__MOCK_OPEN_URLS__")),
              f"{label} 更新弹层次要按钮可正常点击", page.evaluate("window.__MOCK_OPEN_URLS__"))
        page.screenshot(path=os.path.join(SHOTS, "update_layout_%dx%d.png" % (vw, vh)))
        check(not errs, f"{label} 无 JS 报错", errs)
        ctx.close()


def main():
    os.makedirs(SHOTS, exist_ok=True)
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True, executable_path=os.environ.get("CHROME_PATH", "/usr/local/bin/chromium"),
                                    args=["--allow-file-access-from-files", "--no-sandbox"])
        url = "file://" + ASSETS

        # 逻辑层测试（以已登录身份启动，便于同时测 mine 接口；公开榜接口不依赖登录）
        ctx = browser.new_context(viewport={"width": 390, "height": 844}, locale="zh-CN")
        ctx.add_init_script(build_real_mock("豆包奶豆"))
        page = ctx.new_page()
        errs = []
        page.on("pageerror", lambda e: errs.append(str(e)))
        page.goto(url)
        page.wait_for_timeout(700)
        check("window.__MOCK__" in page.evaluate("Object.keys(window).includes('__MOCK__') ? 'window.__MOCK__' : 'no'"), "真实数据模拟桥已注入")
        check(page.evaluate("window.__app.state.mode") == "mine" and page.evaluate("window.__app.state.user && window.__app.state.user.name") == "豆包奶豆", "启动后自动进入我的策略模式", page.evaluate("[window.__app.state.mode, window.__app.state.user]"))
        run_level_tests(page)
        check(not errs, "逻辑测试无 JS 运行时报错", errs)
        ctx.close()

        run_ui_public_test(browser, url)
        run_ui_mine_test(browser, url)
        run_ui_carbon_speed_fallback_test(browser, url)
        run_ui_manage_test(browser, url)
        run_ui_strategy_actions_test(browser, url)
        run_ui_narrow_test(browser, url)
        run_ui_settings_test(browser, url)
        run_ui_app_update_test(browser, url)
        run_ui_update_extras_test(browser, url)
        run_ui_quota_test(browser, url)
        run_ui_tank_ranks_test(browser, url)
        run_ui_career_test(browser, url)
        run_ui_updates_test(browser, url)
        run_ui_avatar_test(browser, url)
        run_ui_submit_test(browser, url)
        run_ui_submit_games_test(browser, url)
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