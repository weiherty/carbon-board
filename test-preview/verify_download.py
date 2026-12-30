#!/usr/bin/env python3
"""策略源码下载功能端到端验证（真实接口夹具 + 原生桥 mock，仅开发测试，不进入 APK）。"""
import os
import sys
from playwright.sync_api import sync_playwright

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
from verify_real import build_real_mock  # noqa: E402

ASSETS = os.path.join(ROOT, "assets", "index.html")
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


def no_h_overflow(page, selector=".sheet"):
    return page.evaluate(
        """(sel) => {
          const el = document.querySelector(sel);
          if (!el) return {ok: false, reason: 'no element'};
          const docOver = Math.max(document.documentElement.scrollWidth, document.body.scrollWidth) - window.innerWidth;
          const sheetOver = el.scrollWidth - el.clientWidth;
          return {ok: docOver <= 1 && sheetOver <= 0, docOver, sheetOver};
        }""",
        selector,
    )


def main():
    os.makedirs(SHOTS, exist_ok=True)
    with sync_playwright() as p:
        browser = p.chromium.launch(
            headless=True,
            executable_path=os.environ.get("CHROME_PATH", "/usr/local/bin/chromium"),
            args=["--allow-file-access-from-files", "--no-sandbox"],
        )
        url = "file://" + ASSETS
        ctx = browser.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=2,
                                  is_mobile=True, has_touch=True, locale="zh-CN")
        ctx.add_init_script(build_real_mock("豆包奶豆"))
        page = ctx.new_page()
        errs = []
        page.on("pageerror", lambda e: errs.append(str(e)))
        page.goto(url)
        page.wait_for_timeout(750)

        print("== 1. 自有策略（Carbon）下载入口与成功下载 ==")
        check(page.evaluate("window.__app.state.mode") == "mine", "启动进入我的策略模式")
        carbon_id = page.locator('#list .card').nth(0).get_attribute("data-id")
        carbon_name = page.locator('#list .card').nth(0).locator('.card-name').inner_text()
        page.click('#list .card >> nth=0')
        page.wait_for_timeout(250)
        btn = page.locator('#sheet [data-act="download-strategy"]')
        check(btn.count() == 1, "自有策略详情显示下载按钮")
        check(btn.inner_text() == "下载策略源码" and btn.locator("svg").count() == 1,
              "下载按钮文案与图标正确", btn.inner_text())
        check(btn.get_attribute("data-game") == "carbon" and btn.get_attribute("data-id") == carbon_id
              and btn.get_attribute("data-name") == carbon_name,
              "下载按钮携带正确的游戏/策略 ID/名称", (btn.get_attribute("data-game"), btn.get_attribute("data-id"), btn.get_attribute("data-name")))
        sheet_text = page.locator('#sheet').inner_text()
        check("源码私有" in sheet_text or "已开源" in sheet_text, "详情页保留开源状态提示")

        page.evaluate("window.__MOCK_DOWNLOAD_SOURCE_DELAY__ = 160")
        calls_before = page.evaluate("window.__MOCK_DOWNLOAD_SOURCE_CALLS__.length")
        btn.click()
        page.wait_for_timeout(40)
        check(btn.is_disabled() and btn.inner_text() == "正在下载…", "下载中按钮禁用并显示正在下载", btn.inner_text())
        page.evaluate("document.querySelector('#sheet [data-act=\"download-strategy\"]').click()")
        page.wait_for_timeout(20)
        check(page.evaluate("window.__MOCK_DOWNLOAD_SOURCE_CALLS__.length") == calls_before + 1,
              "下载中重复点击不会重复调用原生下载")
        page.wait_for_timeout(240)
        calls = page.evaluate("window.__MOCK_DOWNLOAD_SOURCE_CALLS__")
        last = calls[-1]
        check(last["game"] == "carbon" and last["strategyId"] == carbon_id and last["name"] == carbon_name,
              "原生下载参数：carbon + 策略 ID + 策略名", last)
        check("已保存到 Download/CarbonBoard/" in page.locator('#toast').inner_text() and carbon_name.replace('.py', '') in page.locator('#toast').inner_text(),
              "下载成功 toast 显示保存目录与文件名", page.locator('#toast').inner_text())
        check(not btn.is_disabled() and btn.inner_text() == "下载策略源码" and btn.locator("svg").count() == 1,
              "下载完成后按钮恢复可点击与图文", btn.inner_text())
        page.screenshot(path=os.path.join(SHOTS, "download_01_carbon_detail.png"))

        print("== 2. 下载失败提示与重试 ==")
        page.evaluate("window.__MOCK_DOWNLOAD_SOURCE_DELAY__ = 25")
        page.evaluate("window.__MOCK_DOWNLOAD_SOURCE_RESULT__ = {ok:false, code:'login_required', error:'登录状态已失效，请重新登录后再下载'}")
        btn.click()
        page.wait_for_timeout(130)
        check(page.locator('#toast').inner_text() == "登录状态已失效，请重新登录后再下载" and "err" in page.locator('#toast').get_attribute("class"),
              "下载失败 toast 展示错误文案和错误样式", page.locator('#toast').inner_text())
        check(not btn.is_disabled() and btn.inner_text() == "下载策略源码", "下载失败后按钮恢复可重试")
        page.evaluate("window.__MOCK_DOWNLOAD_SOURCE_RESULT__ = null")
        btn.click()
        page.wait_for_timeout(130)
        check("已保存到 Download/CarbonBoard/" in page.locator('#toast').inner_text(),
              "失败后重试下载成功", page.locator('#toast').inner_text())
        page.click('#sheet .sheet-close')
        page.wait_for_timeout(150)

        print("== 3. 坦克 / microRTS 自有策略下载 ==")
        page.click('.game-tab[data-tab="tanks"]')
        page.wait_for_timeout(320)
        tank_id = page.locator('#list .card').nth(0).get_attribute('data-id')
        tank_name = page.locator('#list .card').nth(0).locator('.card-name').inner_text()
        page.click('#list .card >> nth=0')
        page.wait_for_timeout(300)
        tbtn = page.locator('#sheet [data-act="download-strategy"]')
        check(tbtn.count() == 1 and tbtn.inner_text() == "下载策略源码" and tbtn.get_attribute("data-game") == "tanks",
              "坦克自有策略详情显示下载按钮", (tbtn.count(), tbtn.inner_text()))
        tbtn.click()
        page.wait_for_timeout(120)
        tcalls = page.evaluate("window.__MOCK_DOWNLOAD_SOURCE_CALLS__")
        check(tcalls[-1]["game"] == "tanks" and tcalls[-1]["strategyId"] == tank_id and tcalls[-1]["name"] == tank_name,
              "坦克下载参数正确", tcalls[-1])
        check("已保存到 Download/CarbonBoard/" in page.locator('#toast').inner_text() and "-tanks.py" in page.locator('#toast').inner_text(),
              "坦克下载成功 toast 显示 -tanks.py 文件", page.locator('#toast').inner_text())
        page.click('#sheet .sheet-close')
        page.wait_for_timeout(120)

        page.click('.game-tab[data-tab="mr"]')
        page.wait_for_timeout(320)
        mr_id = page.locator('#list .card').nth(0).get_attribute('data-id')
        mr_name = page.locator('#list .card').nth(0).locator('.card-name').inner_text()
        page.click('#list .card >> nth=0')
        page.wait_for_timeout(300)
        mbtn = page.locator('#sheet [data-act="download-strategy"]')
        check(mbtn.count() == 1 and mbtn.inner_text() == "下载策略源码" and mbtn.get_attribute("data-game") == "mr",
              "microRTS 自有策略详情显示下载按钮", (mbtn.count(), mbtn.inner_text()))
        mbtn.click()
        page.wait_for_timeout(120)
        mcalls = page.evaluate("window.__MOCK_DOWNLOAD_SOURCE_CALLS__")
        check(mcalls[-1]["game"] == "mr" and mcalls[-1]["strategyId"] == mr_id and mcalls[-1]["name"] == mr_name,
              "microRTS 下载参数正确", mcalls[-1])
        check("已保存到 Download/CarbonBoard/" in page.locator('#toast').inner_text() and "-microrts.py" in page.locator('#toast').inner_text(),
              "microRTS 下载成功 toast 显示 -microrts.py 文件", page.locator('#toast').inner_text())
        page.click('#sheet .sheet-close')
        page.wait_for_timeout(120)

        print("== 4. 公开策略下载入口与非公开策略隐藏 ==")
        page.evaluate("""() => {
          const app = window.__app;
          app.state.mode = 'public';
          const shared = app.mapCarbon({
            id: 'a'.repeat(32), name: '公开策略', author: 'someone', is_public: true,
            rating: 1500, rating_sd: 20, games: 20, wins: 10, draws: 0, status: 'active', created: 1798600000, rank: 8
          });
          const priv = app.mapCarbon({
            id: 'b'.repeat(32), name: '别人私有策略', author: 'someone', is_public: false,
            rating: 1490, rating_sd: 20, games: 20, wins: 9, draws: 0, status: 'active', created: 1798600000, rank: 9
          });
          app.state.data.carbon = [shared, priv];
          app.state.data.tanks = [];
          app.state.data.mr = [];
          app.openDetail('carbon', shared.id);
        }""")
        page.wait_for_timeout(180)
        pbtn = page.locator('#sheet [data-act="download-strategy"]')
        check(pbtn.count() == 1 and pbtn.inner_text() == "下载公开源码", "公开策略详情显示下载公开源码按钮", pbtn.inner_text())
        pbtn.click()
        page.wait_for_timeout(120)
        pcalls = page.evaluate("window.__MOCK_DOWNLOAD_SOURCE_CALLS__")
        check(pcalls[-1]["game"] == "carbon" and pcalls[-1]["strategyId"] == "a" * 32 and pcalls[-1]["name"] == "公开策略",
              "公开策略下载参数正确", pcalls[-1])
        check("已保存到 Download/CarbonBoard/公开策略.py" in page.locator('#toast').inner_text(),
              "公开策略下载成功 toast 正确", page.locator('#toast').inner_text())
        page.evaluate("window.__app.openDetail('carbon', '%s')" % ("b" * 32))
        page.wait_for_timeout(120)
        check(page.locator('#sheet [data-act="download-strategy"]').count() == 0, "未公开且非自己的策略不显示下载按钮")

        print("== 5. 无原生桥兜底与国际化 ==")
        page.evaluate("""() => {
          const app = window.__app;
          app.state.mode = 'mine';
          const own = app.mapCarbon({
            id: 'c'.repeat(32), name: '桥测试策略', author: '豆包奶豆', is_public: false,
            rating: 1500, rating_sd: 20, games: 20, wins: 10, draws: 0, status: 'active', created: 1798600000, rank: 8
          });
          app.state.data.carbon = [own];
          app.state.data.tanks = [];
          app.state.data.mr = [];
          app.openDetail('carbon', own.id);
        }""")
        page.wait_for_timeout(150)
        nbtn = page.locator('#sheet [data-act="download-strategy"]')
        check(nbtn.count() == 1 and nbtn.inner_text() == "下载策略源码", "自有策略在无原生桥时仍显示下载按钮")
        page.evaluate("window.__nativeDownloadBridgeBackup = window.Native.downloadStrategySource; delete window.Native.downloadStrategySource;")
        nbtn.click()
        page.wait_for_timeout(120)
        check("请在「碳榜」App 内下载策略源码" in page.locator('#toast').inner_text() and "err" in page.locator('#toast').get_attribute("class"),
              "无原生下载桥时提示需在 App 内下载", page.locator('#toast').inner_text())
        check(not nbtn.is_disabled() and nbtn.inner_text() == "下载策略源码", "无原生桥错误后按钮恢复")
        page.evaluate("window.Native.downloadStrategySource = window.__nativeDownloadBridgeBackup; delete window.__nativeDownloadBridgeBackup;")
        tr = page.evaluate("""() => ({
          btn: window.CarbonI18N.translate('下载策略源码'),
          pub: window.CarbonI18N.translate('下载公开源码'),
          busy: window.CarbonI18N.translate('正在下载…'),
          saved: window.CarbonI18N.translate('已保存到 Download/CarbonBoard/XFY-MIX105.py'),
          login: window.CarbonI18N.translate('登录状态已失效，请重新登录后再下载'),
          storage: window.CarbonI18N.translate('文件保存失败，请检查存储空间后重试')
        })""")
        check(tr["btn"] == "Download strategy source" and tr["pub"] == "Download public source"
              and tr["busy"] == "Downloading…" and tr["saved"] == "Saved to Download/CarbonBoard/XFY-MIX105.py"
              and tr["login"].startswith("Session expired") and tr["storage"].startswith("Could not save"),
              "下载相关文案英文翻译完整", tr)

        print("== 6. 320px 窄屏布局 ==")
        page.set_viewport_size({"width": 320, "height": 720})
        page.wait_for_timeout(120)
        nov = no_h_overflow(page)
        box = page.evaluate("""() => {
          const b = document.querySelector('#sheet [data-act="download-strategy"]');
          if (!b) return null;
          const r = b.getBoundingClientRect(), sr = document.getElementById('sheet').getBoundingClientRect();
          return {left: r.left, right: r.right, inside: r.left >= sr.left - 1 && r.right <= sr.right + 1, sw: b.scrollWidth, cw: b.clientWidth};
        }""")
        check(nov["ok"] and box and box["inside"] and box["right"] <= 320.5 and box["sw"] <= box["cw"] + 1,
              "320px 下载按钮在弹层内且无溢出", (nov, box))
        page.screenshot(path=os.path.join(SHOTS, "download_02_narrow_320.png"))

        check(not errs, "策略下载测试全程无 JS 报错", errs)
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
