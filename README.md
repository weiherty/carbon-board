# 碳榜 CarbonBoard

Carbon League（捕碳、microRTS、坦克混战）的非官方 Android 客户端。使用原生 WebView 承载前端页面，并通过 Java 桥接实现官网接口请求、头像加载、策略文件选择、策略提交，以及从 GitHub Releases 检查更新、下载 APK 并调起系统安装。

> 非官方客户端，与 Carbon League 官方无关。登录仅用于向官网验证会话，不在本机保存密码；请勿在策略或代码中提交密钥、Cookie 等隐私信息。

## 下载

- 最新版 APK（固定链接，始终指向最新 Release）：[CarbonBoard.apk](https://github.com/weiherty/carbon-board/releases/latest/download/CarbonBoard.apk)
- 查看所有版本：[Releases](https://github.com/weiherty/carbon-board/releases)

## 功能

- 三个游戏榜单：捕碳（综合榜 / 轻量榜 / 极速榜）、microRTS、坦克混战
- 界面布局优化：主界面压缩账号与汇总卡确保首屏露出策略卡；详情页固定底部操作栏；提交与账号弹层紧凑布局与更大触控区域；平板与横屏双列卡片；双周榜期次滑动提示与自动居中
- 我的策略、公开榜按作者查询、个人主页与生涯数据
- 双周榜、策略详情、对局记录、管理动作（公开 / 隐藏 / 删除等）
- 对局回放与战术分析：策略详情新增入口，支持 Carbon / 坦克混战 / microRTS 对局列表筛选与加载更多；Carbon 可内嵌播放官网经典回放，并分析资金走势、关键转折、经济单位统计、行动耗时与关键事件时间线；坦克混战分析名次、车型、击破与存活情况；microRTS 分析胜负、评分变化与双方决策耗时/峰值内存。回放使用原生全屏浮层（Carbon 经典回放由原生固定 CA 抓取后加载，坦克/microRTS 在证书校验通过后加载官网回放页），支持从指定回合切入
- 策略源码下载：自有策略详情页支持下载全部三个游戏的源码（包括私有策略），公开策略详情页可下载公开源码；原生层按官网固定 CA 校验抓取源码并保存到手机 `Download/CarbonBoard` 目录（Android 10+ 使用系统媒体存储，无需额外权限）
- 用户头像展示（官网头像索引 + 原生图片缓存）
- 三游戏策略提交：可选择捕碳、microRTS 或坦克混战，选择 `.py` 文件或粘贴代码，填写名称、说明和公开选项，进入对应官网评测队列；坦克混战支持选择初始坦克型号并展示血量、移速、转速、弹速、容量参数，按官网规则校验策略名（12 个计数单位，中文占 2）
- 简体中文、繁體中文、English 三语，以及跟随系统的浅色 / 深色主题
- 应用内更新：启动时及设置页检查 GitHub 最新 Release，展示更新说明、支持“在 GitHub 查看”与“跳过此版本”；下载完成后校验 SHA-256、包名、版本号与签名证书，已下载的 APK 重启后可直接安装；首次安装需允许安装未知应用
- 适配 Android 17（API 37）：targetSdk 37、minSdk 24，支持 Android 16+ 预测性返回（返回键优先关闭弹层）、平板/折叠屏与横竖屏旋转、大屏与短屏布局；处理 Android 15+ 强制边到边安全区
- 网络安全：官网接口仅信任随包内置的官网 CA 证书（`res/raw/official_ca.pem` 与 `res/raw/official_ca_extra.pem`，Let's Encrypt GEN Y 根/中间证书）并校验证书链与主机名，移除信任任意证书逻辑；官网请求强制直连（忽略系统 Wi-Fi 代理），GitHub 使用系统默认 CA 与证书透明度校验

## 目录结构

```
AndroidManifest.xml           Android 清单（minSdk 24 / targetSdk 37，版本号由构建参数注入）
version.properties            唯一版本源（VERSION_NAME / VERSION_CODE）
build.sh                      直接调用 Android SDK 命令行工具的构建脚本（生成 BuildConfig 与版本化前端资源）
assets/                       前端页面、样式与脚本
  index.html
  app.js
  i18n.js
  s2t.js
  style.css
  *.webp
res/                          Android 资源与多语言字符串（含 zh-CN / zh-TW / zh-HK / en）
  raw/official_ca.pem         官网固定信任根证书（ISRG Root X1，供 Network Security Config 使用）
  raw/official_ca_extra.pem   官网额外内置证书集合（ISRG Root X2、Root YE、Root YR 及 YE1/YE2/YR1/YR2 中间证书）
  xml/network_security_config.xml 官网 CA 固定与明文流量限制
src/com/carbonleague/board/
  MainActivity.java           WebView 容器、原生 HTTP / 图片 / 文件选择与上传桥、GitHub 更新下载与安装桥
  StrategyUpload.java         防机器人挑战求解与 multipart 请求体构造
  UpdateApkProvider.java      仅向系统安装器暴露已下载 APK 的 FileProvider（ContentProvider）
test-preview/                 Playwright 前端与交互回归测试（使用官网响应夹具与 Native mock）
tools/gen_icons.py            生成传统 mipmap 图标的脚本
```

## 构建 APK

环境要求：

- JDK 17
- Android SDK：`platforms/android-37.0`、`build-tools/37.0.0`（Android 17 / API 37）
- Python 3（仅打包 `classes.dex` 的脚本使用）
- 不需要 Gradle

```bash
export JAVA_HOME=/path/to/jdk17
export ANDROID_SDK_ROOT=/path/to/android-sdk

# 签名配置（密钥文件与密码不要提交到仓库）
export KEYSTORE_PATH="$HOME/.android/carbonboard-release.keystore"
export KEYSTORE_PASSWORD="your-keystore-password"
export KEY_ALIAS="carbonboard"
export KEY_PASSWORD="$KEYSTORE_PASSWORD"

# 首次构建前可自行生成签名密钥
keytool -genkeypair -keystore "$KEYSTORE_PATH" \
  -storepass "$KEYSTORE_PASSWORD" -keypass "$KEY_PASSWORD" \
  -alias "$KEY_ALIAS" -keyalg RSA -keysize 2048 -validity 10000 \
  -dname "CN=Carbon Board, OU=Mobile, O=CarbonLeague, L=Shenzhen, ST=Guangdong, C=CN"

./build.sh
```

输出文件位于 `dist/CarbonBoard-v1.0.28.apk`，同时生成固定名称副本 `dist/CarbonBoard.apk`。版本号只需修改 `version.properties`，构建脚本会同步生成 `BuildConfig`、APK 清单版本以及前端资源缓存参数 `?v=<版本>`。发布 GitHub Release 时上传固定名称的 `CarbonBoard.apk`，即可保证上面的最新版固定链接始终指向最新 APK。

可选环境变量：`ANDROID_HOME`（未设置 `ANDROID_SDK_ROOT` 时使用）、`KEY_ALIAS`、`KEY_PASSWORD`（未设置时与 `KEYSTORE_PASSWORD` 相同）。

## 运行测试

```bash
pip install playwright
python3 -m playwright install chromium

# 可选：指定 Chromium 路径（默认 /usr/local/bin/chromium）
export CHROME_PATH=/path/to/chromium
python3 test-preview/verify_real.py
python3 test-preview/verify_match.py
python3 test-preview/verify_download.py

# 纯 Java 校验 StrategyUpload 三游戏请求体与路径
mkdir -p /tmp/carbon-upload-check
javac -encoding UTF-8 -d /tmp/carbon-upload-check src/com/carbonleague/board/StrategyUpload.java test-preview/StrategyUploadCheck.java
java -cp /tmp/carbon-upload-check com.carbonleague.board.StrategyUploadCheck
```

测试通过 mock 的 `window.Native` 桥和离线夹具运行，不会向线上账号提交数据，也不会修改线上策略。

## 说明

- 页面数据来自 `https://117.72.210.134` 官网接口。
- 应用内更新优先读取 GitHub API `releases/latest`（获取版本号、更新说明、APK 大小与 SHA-256），API 不可用时回退到 `releases/latest` 重定向；下载地址限定为 `https://github.com/weiherty/carbon-board/releases/...`。下载完成后校验 SHA-256（若发布资产提供 digest）、ZIP 结构、包名、versionCode 必须大于当前版本、签名证书必须与当前安装包一致，校验通过后才通过 `FileProvider` 交给系统安装器。已下载的最新版 APK 会在下次启动检查时识别为“可安装”。
- 官网 117.72.210.134 实际由 Let's Encrypt GEN Y 证书链签发（叶证书 ← YE1 ← Root YE ← ISRG Root X2 ← ISRG Root X1），不是 Android 系统信任库可直接匹配的自签根：`res/xml/network_security_config.xml` 仅对 `117.72.210.134` 固定信任 `res/raw/official_ca.pem`（ISRG Root X1），供平台回退链路使用；`OfficialTls` 加载 `official_ca.pem` 与 `official_ca_extra.pem` 中的 Let's Encrypt 根/中间证书集合，直接验证叶证书签名链，并解析叶证书 SAN，精确限定只允许 `117.72.210.134`（IP SAN）或同一套证书签发的 ALB 默认证书 `default.domain`。服务器下发的证书链（当前 4 张：叶证书、YE1、Root YE 交叉证书、ISRG Root X2 交叉证书）可以落到内置任意一张锚点证书；若自定义 TLS 会话建立失败，会回退到系统默认 SSLSocketFactory（Network Security Config 对官网同样只信任 `@raw/official_ca`），并由同一 HostnameVerifier 再次校验内置证书链与 SAN。刷新失败时会显示精简异常原因（包含叶证书 subject/issuer、内置锚点、是否同名及签名是否匹配、SAN、链路长度），logcat（CarbonBoard）保留完整堆栈。GitHub 请求继续使用系统默认 CA 与证书透明度校验。若官网更换证书链，需要同步更新 `res/raw/official_ca.pem` 与 `res/raw/official_ca_extra.pem`。
- 前端版本号通过原生桥 `Native.appVersion()` 读取 `BuildConfig.VERSION_NAME`，浏览器预览时降级为 `dev`。
- 策略提交前会按官网要求完成 `/api/antibot/challenge` 的 SHA-256 工作量证明，再按所选游戏向 `/api/submit`（捕碳）、`/api/tanks/submit`（坦克，附加 `tank_type`）、`/api/microrts/submit`（microRTS，未公开时显式提交 `is_public=off`）发送 `multipart/form-data` 请求；粘贴提交的默认文件名分别为 `submission.py` 与 `agent.py`。
- 签名密钥、构建产物、测试截图和官网前端参考资料不纳入版本控制。
