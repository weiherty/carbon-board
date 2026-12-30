#!/usr/bin/env bash
# 构建「碳榜」APK（无需 Gradle，直接使用 Android SDK 命令行工具）
set -euo pipefail

ROOT="$(cd "$(dirname "$0")" && pwd)"
JAVA_HOME="${JAVA_HOME:-$HOME/android-build/jdk17}"
export JAVA_HOME
export PATH="$JAVA_HOME/bin:$PATH"

SDK="${ANDROID_SDK_ROOT:-${ANDROID_HOME:-$HOME/android-build/sdk}}"
BT="$SDK/build-tools/37.0.0"
ANDROID_JAR="$SDK/platforms/android-37.0/android.jar"
OUT="$ROOT/build"
DIST="$ROOT/dist"
VERSION_FILE="$ROOT/version.properties"
if [ ! -f "$VERSION_FILE" ]; then
  echo "错误：找不到版本配置文件 $VERSION_FILE。" >&2
  exit 1
fi
VERSION_NAME="$(sed -n 's/^VERSION_NAME=//p' "$VERSION_FILE" | head -1 | tr -d '\r')"
VERSION_CODE="$(sed -n 's/^VERSION_CODE=//p' "$VERSION_FILE" | head -1 | tr -d '\r')"
if [ -z "$VERSION_NAME" ] || ! printf '%s' "$VERSION_CODE" | grep -Eq '^[0-9]+$'; then
  echo "错误：version.properties 必须包含 VERSION_NAME 与数字 VERSION_CODE。" >&2
  exit 1
fi
APK_NAME="CarbonBoard-v${VERSION_NAME}.apk"

# 签名配置通过环境变量提供，密钥文件不要提交到仓库：
#   KEYSTORE_PATH（默认 tools/release.keystore）
#   KEYSTORE_PASSWORD（必填）
#   KEY_ALIAS（默认 carbonboard）
#   KEY_PASSWORD（默认与 KEYSTORE_PASSWORD 相同）
KS="${KEYSTORE_PATH:-$ROOT/tools/release.keystore}"
KS_PASS="${KEYSTORE_PASSWORD:-}"
KEY_ALIAS="${KEY_ALIAS:-carbonboard}"
KEY_PASS="${KEY_PASSWORD:-$KS_PASS}"
if [ -z "$KS_PASS" ]; then
  echo "错误：请先设置 KEYSTORE_PASSWORD 环境变量，再运行构建。" >&2
  exit 1
fi
if [ ! -f "$KS" ]; then
  echo "错误：找不到签名密钥 $KS。" >&2
  echo "请用 keytool 生成自己的密钥并通过 KEYSTORE_PATH 指定，密钥不要提交到仓库。" >&2
  exit 1
fi

rm -rf "$OUT"
mkdir -p "$OUT/gen" "$OUT/classes" "$OUT/dex" "$DIST"

# 由 version.properties 生成版本常量和前端缓存版本号，避免多处手写版本号漏改
mkdir -p "$OUT/gen/com/carbonleague/board"
cat > "$OUT/gen/com/carbonleague/board/BuildConfig.java" <<EOF
package com.carbonleague.board;

final class BuildConfig {
    static final String VERSION_NAME = "${VERSION_NAME}";
    static final int VERSION_CODE = ${VERSION_CODE};

    private BuildConfig() { }
}
EOF
rm -rf "$OUT/assets"
cp -R "$ROOT/assets" "$OUT/assets"
python3 - "$OUT/assets/index.html" "$VERSION_NAME" <<'PY'
import pathlib, sys
path = pathlib.Path(sys.argv[1])
version = sys.argv[2]
text = path.read_text(encoding='utf-8')
text = text.replace('__VERSION_NAME__', version)
path.write_text(text, encoding='utf-8')
PY

echo "==> 1/7 aapt2 compile"
"$BT/aapt2" compile --dir "$ROOT/res" -o "$OUT/res.zip"

echo "==> 2/7 aapt2 link"
"$BT/aapt2" link \
  -o "$OUT/base.apk" \
  -I "$ANDROID_JAR" \
  --manifest "$ROOT/AndroidManifest.xml" \
  -A "$OUT/assets" \
  -R "$OUT/res.zip" \
  --java "$OUT/gen" \
  --min-sdk-version 24 \
  --target-sdk-version 37 \
  --version-code "$VERSION_CODE" \
  --version-name "$VERSION_NAME" \
  --auto-add-overlay

echo "==> 3/7 javac"
find "$ROOT/src" "$OUT/gen" -name '*.java' > "$OUT/sources.txt"
javac -encoding UTF-8 -source 8 -target 8 -Xlint:-options \
  -bootclasspath "$ANDROID_JAR" -classpath "$ANDROID_JAR" \
  -d "$OUT/classes" @"$OUT/sources.txt"

echo "==> 4/7 d8 (dex)"
find "$OUT/classes" -name '*.class' > "$OUT/classes.txt"
"$BT/d8" --lib "$ANDROID_JAR" --min-api 24 --output "$OUT/dex" @"$OUT/classes.txt"

echo "==> 5/7 package classes.dex"
python3 - "$OUT/base.apk" "$OUT/dex/classes.dex" "$OUT/unsigned.apk" <<'PY'
import sys, zipfile
base, dex, out = sys.argv[1], sys.argv[2], sys.argv[3]
with zipfile.ZipFile(base, 'r') as zin, zipfile.ZipFile(out, 'w') as zout:
    for item in zin.infolist():
        data = zin.read(item.filename)
        zout.writestr(item, data)
    zout.write(dex, 'classes.dex', compress_type=zipfile.ZIP_DEFLATED)
print('packaged', out)
PY

echo "==> 6/7 zipalign"
"$BT/zipalign" -f -p 4 "$OUT/unsigned.apk" "$OUT/aligned.apk"

echo "==> 7/7 apksigner"
"$BT/apksigner" sign \
  --ks "$KS" --ks-key-alias "$KEY_ALIAS" \
  --ks-pass "pass:$KS_PASS" --key-pass "pass:$KEY_PASS" \
  --out "$DIST/$APK_NAME" "$OUT/aligned.apk"
"$BT/apksigner" verify --verbose "$DIST/$APK_NAME" | head -8

cp -f "$DIST/$APK_NAME" "$DIST/CarbonBoard.apk"

echo "==> DONE: $DIST/$APK_NAME, $DIST/CarbonBoard.apk ($(du -h "$DIST/$APK_NAME" | cut -f1))"