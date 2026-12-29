# 碳榜 CarbonBoard

Carbon League（捕碳、microRTS、坦克混战）的非官方 Android 客户端。使用原生 WebView 承载前端页面，并通过 Java 桥接实现官网接口请求、头像加载、策略文件选择与策略提交。

> 非官方客户端，与 Carbon League 官方无关。登录仅用于向官网验证会话，不在本机保存密码；请勿在策略或代码中提交密钥、Cookie 等隐私信息。

## 下载

- 最新版 APK（固定链接，始终指向最新 Release）：[CarbonBoard.apk](https://github.com/weiherty/carbon-board/releases/latest/download/CarbonBoard.apk)
- 查看所有版本：[Releases](https://github.com/weiherty/carbon-board/releases)

## 功能

- 三个游戏榜单：捕碳（综合榜 / 轻量榜 / 极速榜）、microRTS、坦克混战
- 我的策略、公开榜按作者查询、个人主页与生涯数据
- 双周榜、策略详情、对局记录、管理动作（公开 / 隐藏 / 删除等）
- 用户头像展示（官网头像索引 + 原生图片缓存）
- 策略提交：选择 `.py` 文件或粘贴代码，填写名称、说明和公开选项，进入官网评测队列
- 简体中文、繁體中文、English 三语，以及跟随系统的浅色 / 深色主题

## 目录结构

```
AndroidManifest.xml           Android 清单（minSdk 24 / targetSdk 34）
build.sh                      直接调用 Android SDK 命令行工具的构建脚本
assets/                       前端页面、样式与脚本
  index.html
  app.js
  i18n.js
  s2t.js
  style.css
  *.webp
res/                          Android 资源与多语言字符串
src/com/carbonleague/board/
  MainActivity.java           WebView 容器、原生 HTTP / 图片 / 文件选择与上传桥
  StrategyUpload.java         防机器人挑战求解与 multipart 请求体构造
test-preview/                 Playwright 前端与交互回归测试（使用官网响应夹具与 Native mock）
tools/gen_icons.py            生成传统 mipmap 图标的脚本
```

## 构建 APK

环境要求：

- JDK 17
- Android SDK：`platforms/android-34`、`build-tools/34.0.0`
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

输出文件位于 `dist/CarbonBoard-v1.0.17.apk`，同时生成固定名称副本 `dist/CarbonBoard.apk`。发布 GitHub Release 时上传固定名称的 `CarbonBoard.apk`，即可保证上面的最新版固定链接始终指向最新 APK。

可选环境变量：`ANDROID_HOME`（未设置 `ANDROID_SDK_ROOT` 时使用）、`KEY_ALIAS`、`KEY_PASSWORD`（未设置时与 `KEYSTORE_PASSWORD` 相同）。

## 运行测试

```bash
pip install playwright
python3 -m playwright install chromium

# 可选：指定 Chromium 路径（默认 /usr/local/bin/chromium）
export CHROME_PATH=/path/to/chromium
python3 test-preview/verify_real.py
```

测试通过 mock 的 `window.Native` 桥和离线夹具运行，不会向线上账号提交数据，也不会修改线上策略。

## 说明

- 页面数据来自 `https://117.72.210.134` 官网接口。
- 策略提交前会按官网要求完成 `/api/antibot/challenge` 的 SHA-256 工作量证明，再向 `/api/submit` 发送 `multipart/form-data` 请求。
- 签名密钥、构建产物、测试截图和官网前端参考资料不纳入版本控制。
