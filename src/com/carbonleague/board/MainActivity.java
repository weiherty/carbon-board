package com.carbonleague.board;

import android.app.Activity;
import android.content.ActivityNotFoundException;
import android.content.Context;
import android.content.Intent;
import android.content.SharedPreferences;
import android.database.Cursor;
import android.graphics.Color;
import android.content.res.Configuration;
import android.net.Uri;
import android.os.Build;
import android.os.Bundle;
import android.os.Handler;
import android.os.Looper;
import android.os.SystemClock;
import android.provider.OpenableColumns;
import android.util.Base64;
import android.util.Log;
import android.view.View;
import android.webkit.ConsoleMessage;
import android.webkit.JavascriptInterface;
import android.webkit.ValueCallback;
import android.webkit.WebChromeClient;
import android.webkit.WebResourceRequest;
import android.webkit.WebSettings;
import android.webkit.WebView;
import android.webkit.WebViewClient;
import android.widget.FrameLayout;

import org.json.JSONObject;

import java.io.ByteArrayOutputStream;
import java.io.InputStream;
import java.io.OutputStream;
import java.net.HttpURLConnection;
import java.net.URL;
import java.nio.charset.StandardCharsets;
import java.security.SecureRandom;
import java.security.cert.X509Certificate;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.regex.Pattern;

import javax.net.ssl.HostnameVerifier;
import javax.net.ssl.HttpsURLConnection;
import javax.net.ssl.SSLContext;
import javax.net.ssl.SSLSession;
import javax.net.ssl.SSLSocketFactory;
import javax.net.ssl.TrustManager;
import javax.net.ssl.X509TrustManager;

/**
 * 碳榜 · Carbon League 策略成绩看板
 * 原生外壳：WebView 渲染本地页面，网络请求经 JS Bridge 走系统 HTTPS 客户端
 * （官网使用自签证书，这里对 117.72.210.134 做证书信任处理）。
 */
public class MainActivity extends Activity {
    private static final String TAG = "CarbonBoard";
    private static final String BASE = "https://117.72.210.134";
    private static final String USER_AGENT = "Mozilla/5.0 (Linux; Android) CarbonBoard/1.0.17";
    private static final Pattern AVATAR_PATH = Pattern.compile("^/avatars/[0-9a-f]{64}\\.png$");
    private static final int REQ_PICK_STRATEGY_FILE = 4107;
    private static final long ANTIBOT_TICKET_MAX_AGE_MS = 45000L;
    private static final String PREFS = "carbon_board";
    private static final String COLOR_DARK = "#0d0f13";
    private static final String COLOR_LIGHT = "#f4f6f9";

    private WebView webView;
    private FrameLayout rootView;
    private SharedPreferences prefs;
    private final ExecutorService io = Executors.newFixedThreadPool(4);
    private final Handler main = new Handler(Looper.getMainLooper());
    private final ConcurrentHashMap<String, String> results = new ConcurrentHashMap<>();
    private final ConcurrentHashMap<String, String> imageResults = new ConcurrentHashMap<>();
    private final ConcurrentHashMap<String, String> fileResults = new ConcurrentHashMap<>();
    private String pendingPickId;
    private final Object selectedFileLock = new Object();
    private String selectedFileHandle;
    private String selectedFileName;
    private byte[] selectedFileBytes;
    private long selectedFileSeq;
    private final Object antibotLock = new Object();
    private AntibotTicket cachedAntibotTicket;
    private SSLSocketFactory trustAllFactory;
    private final HostnameVerifier trustAllHosts = new HostnameVerifier() {
        @Override
        public boolean verify(String hostname, SSLSession session) {
            return true;
        }
    };

    @Override
    protected void onCreate(Bundle savedInstanceState) {
        super.onCreate(savedInstanceState);
        prefs = getSharedPreferences(PREFS, Context.MODE_PRIVATE);
        boolean startupDark = resolveDark(prefs.getString("theme_mode", "system"));
        int startupBg = Color.parseColor(startupDark ? COLOR_DARK : COLOR_LIGHT);

        FrameLayout root = new FrameLayout(this);
        root.setBackgroundColor(startupBg);
        rootView = root;

        webView = new WebView(this);
        webView.setBackgroundColor(startupBg);
        webView.setOverScrollMode(View.OVER_SCROLL_NEVER);

        WebSettings ws = webView.getSettings();
        ws.setJavaScriptEnabled(true);
        ws.setDomStorageEnabled(true);
        ws.setAllowFileAccess(true);
        ws.setAllowContentAccess(false);
        ws.setSupportZoom(false);
        ws.setBuiltInZoomControls(false);
        ws.setDisplayZoomControls(false);
        ws.setTextZoom(100);
        ws.setCacheMode(WebSettings.LOAD_DEFAULT);
        ws.setMediaPlaybackRequiresUserGesture(true);
        ws.setUserAgentString(ws.getUserAgentString() + " CarbonBoard/1.0.17");

        webView.setWebChromeClient(new WebChromeClient() {
            @Override
            public boolean onConsoleMessage(ConsoleMessage cm) {
                if (cm != null) Log.d(TAG, cm.message() + " @" + cm.lineNumber());
                return true;
            }
        });
        webView.setWebViewClient(new WebViewClient() {
            @Override
            public boolean shouldOverrideUrlLoading(WebView view, WebResourceRequest request) {
                return handleUri(request != null ? request.getUrl() : null);
            }

            @Override
            public boolean shouldOverrideUrlLoading(WebView view, String url) {
                return handleUri(url != null ? Uri.parse(url) : null);
            }
        });

        webView.addJavascriptInterface(new Bridge(), "Native");
        root.addView(webView, new FrameLayout.LayoutParams(
                FrameLayout.LayoutParams.MATCH_PARENT, FrameLayout.LayoutParams.MATCH_PARENT));
        setContentView(root);
        applySystemBars(startupDark);
        webView.loadUrl("file:///android_asset/index.html");
    }

    private boolean resolveDark(String mode) {
        if ("dark".equals(mode)) return true;
        if ("light".equals(mode)) return false;
        int mask = getResources().getConfiguration().uiMode & Configuration.UI_MODE_NIGHT_MASK;
        return mask == Configuration.UI_MODE_NIGHT_YES;
    }

    private void applySystemBars(boolean dark) {
        int bg = Color.parseColor(dark ? COLOR_DARK : COLOR_LIGHT);
        getWindow().setStatusBarColor(bg);
        getWindow().setNavigationBarColor(bg);
        if (rootView != null) rootView.setBackgroundColor(bg);
        if (webView != null) webView.setBackgroundColor(bg);
        View decor = getWindow().getDecorView();
        int flags = decor.getSystemUiVisibility();
        if (dark) {
            flags &= ~View.SYSTEM_UI_FLAG_LIGHT_STATUS_BAR;
            if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.O) {
                flags &= ~View.SYSTEM_UI_FLAG_LIGHT_NAVIGATION_BAR;
            }
        } else {
            flags |= View.SYSTEM_UI_FLAG_LIGHT_STATUS_BAR;
            if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.O) {
                flags |= View.SYSTEM_UI_FLAG_LIGHT_NAVIGATION_BAR;
            }
        }
        decor.setSystemUiVisibility(flags);
    }

    @Override
    public void onConfigurationChanged(Configuration newConfig) {
        super.onConfigurationChanged(newConfig);
        applySystemBars(resolveDark(prefs.getString("theme_mode", "system")));
        if (webView != null) {
            webView.evaluateJavascript("window.__nativeSystemChange && window.__nativeSystemChange()", null);
        }
    }

    private boolean handleUri(Uri uri) {
        if (uri == null) return false;
        String scheme = uri.getScheme();
        if ("file".equals(scheme)) return false;
        if ("http".equals(scheme) || "https".equals(scheme)) {
            try {
                startActivity(new Intent(Intent.ACTION_VIEW, uri));
            } catch (Exception e) {
                Log.w(TAG, "open url failed", e);
            }
            return true;
        }
        return true;
    }

    @Override
    protected void onActivityResult(int requestCode, int resultCode, Intent data) {
        super.onActivityResult(requestCode, resultCode, data);
        if (requestCode != REQ_PICK_STRATEGY_FILE) return;
        final String id = pendingPickId;
        pendingPickId = null;
        if (id == null) return;
        Uri uri = (resultCode == RESULT_OK && data != null) ? data.getData() : null;
        if (uri == null) {
            finishFilePick(id, filePickError("cancelled"));
            return;
        }
        final Uri pickedUri = uri;
        io.execute(new Runnable() {
            @Override
            public void run() {
                finishFilePick(id, readPickedFile(pickedUri));
            }
        });
    }

    private void finishFilePick(String id, String result) {
        fileResults.put(id, result == null ? filePickError("read_failed") : result);
        main.post(new Runnable() {
            @Override
            public void run() {
                if (webView != null) {
                    webView.evaluateJavascript(
                            "window.__nativeFileDone && window.__nativeFileDone('" + id + "')", null);
                }
            }
        });
    }

    private static String filePickError(String code) {
        try {
            JSONObject obj = new JSONObject();
            obj.put("ok", false);
            obj.put("code", code == null ? "read_failed" : code);
            return obj.toString();
        } catch (Exception e) {
            return "{\"ok\":false,\"code\":\"read_failed\"}";
        }
    }

    private String readPickedFile(Uri uri) {
        String displayName = null;
        long reportedSize = -1;
        Cursor cursor = null;
        try {
            cursor = getContentResolver().query(uri,
                    new String[]{OpenableColumns.DISPLAY_NAME, OpenableColumns.SIZE}, null, null, null);
            if (cursor != null && cursor.moveToFirst()) {
                int nameIdx = cursor.getColumnIndex(OpenableColumns.DISPLAY_NAME);
                if (nameIdx >= 0 && !cursor.isNull(nameIdx)) displayName = cursor.getString(nameIdx);
                int sizeIdx = cursor.getColumnIndex(OpenableColumns.SIZE);
                if (sizeIdx >= 0 && !cursor.isNull(sizeIdx)) reportedSize = cursor.getLong(sizeIdx);
            }
        } catch (Exception e) {
            Log.w(TAG, "read file meta failed: " + e);
        } finally {
            if (cursor != null) {
                try { cursor.close(); } catch (Exception ignored) { }
            }
        }
        if (displayName == null || displayName.trim().length() == 0) {
            String last = uri.getLastPathSegment();
            if (last != null) {
                int colon = last.lastIndexOf(':');
                displayName = colon >= 0 ? last.substring(colon + 1) : last;
                int slash = Math.max(displayName.lastIndexOf('/'), displayName.lastIndexOf('\\'));
                if (slash >= 0) displayName = displayName.substring(slash + 1);
            }
        }
        String filename = StrategyUpload.safeFilename(displayName);
        if (!filename.toLowerCase(Locale.ROOT).endsWith(".py")) return filePickError("not_py");
        if (reportedSize > StrategyUpload.MAX_SOURCE_BYTES) return filePickError("too_large");
        InputStream in = null;
        try {
            in = getContentResolver().openInputStream(uri);
            if (in == null) return filePickError("read_failed");
            ByteArrayOutputStream bos = new ByteArrayOutputStream();
            byte[] buf = new byte[8192];
            int n;
            while ((n = in.read(buf)) > 0) {
                if (bos.size() + n > StrategyUpload.MAX_SOURCE_BYTES) return filePickError("too_large");
                bos.write(buf, 0, n);
            }
            byte[] bytes = bos.toByteArray();
            if (bytes.length == 0) return filePickError("empty");
            String handle;
            synchronized (selectedFileLock) {
                selectedFileSeq++;
                handle = "f" + selectedFileSeq;
                selectedFileHandle = handle;
                selectedFileName = filename;
                selectedFileBytes = bytes;
            }
            JSONObject out = new JSONObject();
            out.put("ok", true);
            out.put("handle", handle);
            out.put("name", filename);
            out.put("size", bytes.length);
            return out.toString();
        } catch (Exception e) {
            Log.w(TAG, "read picked file failed: " + e);
            return filePickError("read_failed");
        } finally {
            if (in != null) {
                try { in.close(); } catch (Exception ignored) { }
            }
        }
    }

    @Override
    public void onBackPressed() {
        if (webView == null) {
            super.onBackPressed();
            return;
        }
        webView.evaluateJavascript("(window.__handleBack && window.__handleBack()) === true",
                new ValueCallback<String>() {
                    @Override
                    public void onReceiveValue(String value) {
                        if (!"true".equals(value)) {
                            MainActivity.super.onBackPressed();
                        }
                    }
                });
    }

    @Override
    protected void onDestroy() {
        io.shutdownNow();
        synchronized (selectedFileLock) {
            selectedFileHandle = null;
            selectedFileName = null;
            selectedFileBytes = null;
        }
        synchronized (antibotLock) {
            cachedAntibotTicket = null;
        }
        fileResults.clear();
        if (webView != null) {
            webView.removeJavascriptInterface("Native");
        }
        super.onDestroy();
    }

    private final class Bridge {
        @JavascriptInterface
        public void request(final String id, final String method, final String path,
                            final String body, final String csrf) {
            if (id == null || !id.matches("[A-Za-z0-9_]{1,40}")) return;
            io.execute(new Runnable() {
                @Override
                public void run() {
                    String wrapper;
                    try {
                        wrapper = httpCall(method, path, body, csrf);
                    } catch (Exception e) {
                        wrapper = errorWrapper("网络连接失败，请检查网络后重试");
                        Log.w(TAG, "http error: " + e);
                    }
                    results.put(id, wrapper);
                    main.post(new Runnable() {
                        @Override
                        public void run() {
                            if (webView != null) {
                                webView.evaluateJavascript(
                                        "window.__nativeDone && window.__nativeDone('" + id + "')", null);
                            }
                        }
                    });
                }
            });
        }

        @JavascriptInterface
        public String takeResult(String id) {
            if (id == null) return errorWrapper("bad id");
            String s = results.remove(id);
            return s != null ? s : errorWrapper("no result");
        }

        @JavascriptInterface
        public void image(final String id, final String path) {
            if (id == null || !id.matches("[A-Za-z0-9_]{1,40}")) return;
            io.execute(new Runnable() {
                @Override
                public void run() {
                    String dataUrl;
                    try {
                        dataUrl = fetchImage(path);
                    } catch (Exception e) {
                        dataUrl = "";
                        Log.w(TAG, "avatar image error: " + e);
                    }
                    imageResults.put(id, dataUrl == null ? "" : dataUrl);
                    main.post(new Runnable() {
                        @Override
                        public void run() {
                            if (webView != null) {
                                webView.evaluateJavascript(
                                        "window.__nativeImageDone && window.__nativeImageDone('" + id + "')", null);
                            }
                        }
                    });
                }
            });
        }

        @JavascriptInterface
        public String takeImageResult(String id) {
            if (id == null) return "";
            String s = imageResults.remove(id);
            return s != null ? s : "";
        }

        @JavascriptInterface
        public void pickStrategyFile(final String id) {
            if (id == null || !id.matches("[A-Za-z0-9_]{1,40}")) return;
            main.post(new Runnable() {
                @Override
                public void run() {
                    if (pendingPickId != null) {
                        fileResults.put(id, filePickError("busy"));
                        if (webView != null) {
                            webView.evaluateJavascript(
                                    "window.__nativeFileDone && window.__nativeFileDone('" + id + "')", null);
                        }
                        return;
                    }
                    pendingPickId = id;
                    try {
                        Intent intent = new Intent(Intent.ACTION_OPEN_DOCUMENT);
                        intent.addCategory(Intent.CATEGORY_OPENABLE);
                        intent.setType("*/*");
                        startActivityForResult(intent, REQ_PICK_STRATEGY_FILE);
                    } catch (ActivityNotFoundException e) {
                        pendingPickId = null;
                        fileResults.put(id, filePickError("picker_unavailable"));
                        if (webView != null) {
                            webView.evaluateJavascript(
                                    "window.__nativeFileDone && window.__nativeFileDone('" + id + "')", null);
                        }
                    } catch (Exception e) {
                        pendingPickId = null;
                        Log.w(TAG, "pickStrategyFile failed: " + e);
                        fileResults.put(id, filePickError("picker_failed"));
                        if (webView != null) {
                            webView.evaluateJavascript(
                                    "window.__nativeFileDone && window.__nativeFileDone('" + id + "')", null);
                        }
                    }
                }
            });
        }

        @JavascriptInterface
        public String takeStrategyFileResult(String id) {
            if (id == null) return filePickError("no_result");
            String s = fileResults.remove(id);
            return s != null ? s : filePickError("no_result");
        }

        @JavascriptInterface
        public void clearStrategyFile(String handle) {
            clearSelectedFile(handle);
        }

        @JavascriptInterface
        public void prepareStrategyUpload() {
            io.execute(new Runnable() {
                @Override
                public void run() {
                    try {
                        synchronized (antibotLock) {
                            if (cachedAntibotTicket != null
                                    && SystemClock.elapsedRealtime() - cachedAntibotTicket.fetchedAtMs < ANTIBOT_TICKET_MAX_AGE_MS) {
                                return;
                            }
                        }
                        AntibotTicket ticket = fetchAntibotTicket("");
                        synchronized (antibotLock) {
                            cachedAntibotTicket = ticket;
                        }
                    } catch (Exception e) {
                        Log.w(TAG, "prepare antibot failed: " + e);
                    }
                }
            });
        }

        @JavascriptInterface
        public void uploadStrategyFile(final String id, final String handle, final String name,
                                       final String description, final String isPublic, final String csrf) {
            if (id == null || !id.matches("[A-Za-z0-9_]{1,40}")) return;
            io.execute(new Runnable() {
                @Override
                public void run() {
                    byte[] bytes = null;
                    String filename = null;
                    synchronized (selectedFileLock) {
                        if (handle != null && handle.equals(selectedFileHandle)) {
                            bytes = selectedFileBytes;
                            filename = selectedFileName;
                        }
                    }
                    if (bytes == null || bytes.length == 0) {
                        completeRequest(id, errorWrapper("请选择非空 .py 策略文件"));
                    } else if (bytes.length > StrategyUpload.MAX_SOURCE_BYTES) {
                        completeRequest(id, errorWrapper("文件超过 10 MB，请重新选择"));
                    } else {
                        runStrategyUpload(id, bytes, filename, name, description, isPublic, csrf);
                    }
                }
            });
        }

        @JavascriptInterface
        public void uploadStrategyPaste(final String id, final String code, final String name,
                                        final String description, final String isPublic, final String csrf) {
            if (id == null || !id.matches("[A-Za-z0-9_]{1,40}")) return;
            io.execute(new Runnable() {
                @Override
                public void run() {
                    byte[] bytes = (code == null ? "" : code).getBytes(StandardCharsets.UTF_8);
                    if (bytes.length == 0) {
                        completeRequest(id, errorWrapper("请粘贴完整的 Python 策略代码"));
                    } else if (bytes.length > StrategyUpload.MAX_SOURCE_BYTES) {
                        completeRequest(id, errorWrapper("源码超过 10 MB，请缩小后提交"));
                    } else {
                        runStrategyUpload(id, bytes, "submission.py", name, description, isPublic, csrf);
                    }
                }
            });
        }

        @JavascriptInterface
        public void clearSession() {
            prefs.edit().remove("cookie").apply();
            synchronized (antibotLock) {
                cachedAntibotTicket = null;
            }
        }

        @JavascriptInterface
        public void setThemeMode(final String mode) {
            if (!"light".equals(mode) && !"dark".equals(mode) && !"system".equals(mode)) return;
            prefs.edit().putString("theme_mode", mode).apply();
            main.post(new Runnable() {
                @Override
                public void run() {
                    applySystemBars(resolveDark(mode));
                }
            });
        }

        @JavascriptInterface
        public void openUrl(String url) {
            try {
                if (url != null && url.startsWith("http")) {
                    Intent i = new Intent(Intent.ACTION_VIEW, Uri.parse(url));
                    i.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK);
                    MainActivity.this.startActivity(i);
                }
            } catch (Exception e) {
                Log.w(TAG, "openUrl failed", e);
            }
        }
    }

    private void completeRequest(final String id, String wrapper) {
        results.put(id, wrapper);
        main.post(new Runnable() {
            @Override
            public void run() {
                if (webView != null) {
                    webView.evaluateJavascript(
                            "window.__nativeDone && window.__nativeDone('" + id + "')", null);
                }
            }
        });
    }

    private void clearSelectedFile(String handle) {
        synchronized (selectedFileLock) {
            if (handle == null || handle.length() == 0 || handle.equals(selectedFileHandle)) {
                selectedFileHandle = null;
                selectedFileName = null;
                selectedFileBytes = null;
            }
        }
    }

    private static boolean flagEnabled(String value) {
        return "1".equals(value) || "true".equals(value) || "on".equals(value);
    }

    private void runStrategyUpload(String id, byte[] bytes, String filename, String name,
                                   String description, String isPublic, String csrf) {
        try {
            String wrapper = uploadCall(bytes, filename, name, description, flagEnabled(isPublic), csrf);
            completeRequest(id, wrapper);
        } catch (Exception e) {
            Log.w(TAG, "strategy upload failed: " + e);
            completeRequest(id, errorWrapper("上传失败，请检查网络后重试"));
        }
    }

    private void applyTrust(HttpURLConnection conn) throws Exception {
        if (conn instanceof HttpsURLConnection) {
            HttpsURLConnection h = (HttpsURLConnection) conn;
            h.setSSLSocketFactory(getTrustAllFactory());
            h.setHostnameVerifier(trustAllHosts);
        }
    }

    private void captureSessionCookie(HttpURLConnection conn) {
        Map<String, List<String>> headers = conn.getHeaderFields();
        if (headers == null) return;
        for (Map.Entry<String, List<String>> e : headers.entrySet()) {
            if (e.getKey() != null && "set-cookie".equalsIgnoreCase(e.getKey()) && e.getValue() != null) {
                for (String sc : e.getValue()) {
                    if (sc != null && sc.startsWith("session=")) {
                        int semi = sc.indexOf(';');
                        String pair = semi >= 0 ? sc.substring(0, semi) : sc;
                        String lower = sc.toLowerCase();
                        if ("session=".equals(pair) || lower.contains("max-age=0")) {
                            prefs.edit().remove("cookie").apply();
                        } else {
                            prefs.edit().putString("cookie", pair).apply();
                        }
                    }
                }
            }
        }
    }

    private static final class AntibotTicket {
        final String token;
        final String solution;
        final long fetchedAtMs;
        final int minAgeSec;

        AntibotTicket(String token, String solution, long fetchedAtMs, int minAgeSec) {
            this.token = token;
            this.solution = solution;
            this.fetchedAtMs = fetchedAtMs;
            this.minAgeSec = minAgeSec;
        }
    }

    private AntibotTicket fetchAntibotTicket(String csrf) throws Exception {
        URL url = new URL(BASE + "/api/antibot/challenge");
        HttpURLConnection conn = (HttpURLConnection) url.openConnection();
        applyTrust(conn);
        conn.setConnectTimeout(12000);
        conn.setReadTimeout(25000);
        conn.setInstanceFollowRedirects(false);
        conn.setUseCaches(false);
        conn.setRequestMethod("GET");
        conn.setRequestProperty("Accept", "application/json, text/plain, */*");
        conn.setRequestProperty("Accept-Encoding", "identity");
        conn.setRequestProperty("User-Agent", USER_AGENT);
        String cookie = prefs.getString("cookie", "");
        if (cookie.length() > 0) conn.setRequestProperty("Cookie", cookie);
        if (csrf != null && csrf.length() > 0) conn.setRequestProperty("X-CSRF-Token", csrf);
        int status = conn.getResponseCode();
        captureSessionCookie(conn);
        InputStream in = (status >= 200 && status < 400) ? conn.getInputStream() : conn.getErrorStream();
        String text = readAll(in);
        conn.disconnect();
        if (status < 200 || status >= 300) throw new Exception("antibot HTTP " + status);
        JSONObject data = new JSONObject(text == null ? "" : text);
        String token = data.optString("token", "");
        if (token.length() == 0) throw new Exception("antibot missing token");
        int difficulty = data.optInt("difficulty", 3);
        int minAge = Math.max(0, data.optInt("min_age", 0));
        long fetchedAt = SystemClock.elapsedRealtime();
        String solution = StrategyUpload.solveAntibot(token, difficulty);
        return new AntibotTicket(token, solution, fetchedAt, minAge);
    }

    private AntibotTicket takeAntibotTicket(String csrf) throws Exception {
        AntibotTicket ticket;
        synchronized (antibotLock) {
            ticket = cachedAntibotTicket;
            cachedAntibotTicket = null;
        }
        long now = SystemClock.elapsedRealtime();
        if (ticket == null || now - ticket.fetchedAtMs > ANTIBOT_TICKET_MAX_AGE_MS) {
            ticket = fetchAntibotTicket(csrf);
        }
        long waitMs = ticket.minAgeSec * 1000L - (SystemClock.elapsedRealtime() - ticket.fetchedAtMs);
        if (waitMs > 0) {
            try {
                Thread.sleep(Math.min(waitMs, 10000L));
            } catch (InterruptedException e) {
                Thread.currentThread().interrupt();
            }
        }
        return ticket;
    }

    private String uploadCall(byte[] fileBytes, String filename, String name, String description,
                              boolean isPublic, String csrf) throws Exception {
        AntibotTicket ticket = takeAntibotTicket(csrf);
        String boundary = StrategyUpload.newBoundary();
        byte[] payload = StrategyUpload.buildMultipart(boundary, name, description, isPublic,
                ticket.token, ticket.solution, filename, fileBytes);
        URL url = new URL(BASE + "/api/submit");
        HttpURLConnection conn = (HttpURLConnection) url.openConnection();
        applyTrust(conn);
        conn.setConnectTimeout(15000);
        conn.setReadTimeout(90000);
        conn.setInstanceFollowRedirects(false);
        conn.setUseCaches(false);
        conn.setRequestMethod("POST");
        conn.setRequestProperty("Accept", "application/json, text/plain, */*");
        conn.setRequestProperty("Accept-Encoding", "identity");
        conn.setRequestProperty("User-Agent", USER_AGENT);
        conn.setRequestProperty("Origin", BASE);
        conn.setRequestProperty("Referer", BASE + "/classic.html");
        String cookie = prefs.getString("cookie", "");
        if (cookie.length() > 0) conn.setRequestProperty("Cookie", cookie);
        if (csrf != null && csrf.length() > 0) conn.setRequestProperty("X-CSRF-Token", csrf);
        conn.setDoOutput(true);
        conn.setRequestProperty("Content-Type", "multipart/form-data; boundary=" + boundary);
        conn.setFixedLengthStreamingMode(payload.length);
        OutputStream os = conn.getOutputStream();
        os.write(payload);
        os.flush();
        os.close();

        int status = conn.getResponseCode();
        captureSessionCookie(conn);
        InputStream in = (status >= 200 && status < 400) ? conn.getInputStream() : conn.getErrorStream();
        String text = readAll(in);
        conn.disconnect();

        JSONObject outer = new JSONObject();
        outer.put("status", status);
        outer.put("body", text == null ? "" : text);
        return outer.toString();
    }

    private static String errorWrapper(String message) {
        try {
            JSONObject inner = new JSONObject();
            inner.put("error", message);
            JSONObject outer = new JSONObject();
            outer.put("status", 0);
            outer.put("body", inner.toString());
            return outer.toString();
        } catch (Exception e) {
            return "{\"status\":0,\"body\":\"{\\\"error\\\":\\\"error\\\"}\"}";
        }
    }

    private SSLSocketFactory getTrustAllFactory() throws Exception {
        if (trustAllFactory == null) {
            synchronized (this) {
                if (trustAllFactory == null) {
                    SSLContext sc = SSLContext.getInstance("TLS");
                    sc.init(null, new TrustManager[]{new X509TrustManager() {
                        @Override
                        public void checkClientTrusted(X509Certificate[] chain, String authType) {
                        }

                        @Override
                        public void checkServerTrusted(X509Certificate[] chain, String authType) {
                        }

                        @Override
                        public X509Certificate[] getAcceptedIssuers() {
                            return new X509Certificate[0];
                        }
                    }}, new SecureRandom());
                    trustAllFactory = sc.getSocketFactory();
                }
            }
        }
        return trustAllFactory;
    }

    private String fetchImage(String path) throws Exception {
        if (path == null || !AVATAR_PATH.matcher(path).matches()) return "";
        URL url = new URL(BASE + path);
        HttpURLConnection conn = (HttpURLConnection) url.openConnection();
        if (conn instanceof HttpsURLConnection) {
            HttpsURLConnection h = (HttpsURLConnection) conn;
            h.setSSLSocketFactory(getTrustAllFactory());
            h.setHostnameVerifier(trustAllHosts);
        }
        conn.setConnectTimeout(12000);
        conn.setReadTimeout(25000);
        conn.setInstanceFollowRedirects(false);
        conn.setUseCaches(false);
        conn.setRequestMethod("GET");
        conn.setRequestProperty("Accept", "image/png,image/*;q=0.8");
        conn.setRequestProperty("Accept-Encoding", "identity");
        conn.setRequestProperty("User-Agent", USER_AGENT);
        int status = conn.getResponseCode();
        if (status != 200) {
            conn.disconnect();
            return "";
        }
        String contentType = conn.getContentType();
        InputStream in = conn.getInputStream();
        ByteArrayOutputStream bos = new ByteArrayOutputStream();
        try {
            byte[] buf = new byte[8192];
            int n;
            while ((n = in.read(buf)) > 0) {
                if (bos.size() + n > 2 * 1024 * 1024) return "";
                bos.write(buf, 0, n);
            }
        } finally {
            try { in.close(); } catch (Exception ignored) { }
            conn.disconnect();
        }
        if (bos.size() == 0) return "";
        String mime = "image/png";
        if (contentType != null) {
            String low = contentType.toLowerCase();
            if (low.startsWith("image/")) {
                int semi = contentType.indexOf(';');
                mime = (semi >= 0 ? contentType.substring(0, semi) : contentType).trim();
            }
        }
        return "data:" + mime + ";base64," + Base64.encodeToString(bos.toByteArray(), Base64.NO_WRAP);
    }

    private String httpCall(String method, String path, String body, String csrf) throws Exception {
        if (path == null || !path.startsWith("/api/")) {
            return errorWrapper("不支持的请求路径");
        }
        URL url = new URL(BASE + path);
        HttpURLConnection conn = (HttpURLConnection) url.openConnection();
        if (conn instanceof HttpsURLConnection) {
            HttpsURLConnection h = (HttpsURLConnection) conn;
            h.setSSLSocketFactory(getTrustAllFactory());
            h.setHostnameVerifier(trustAllHosts);
        }
        conn.setConnectTimeout(12000);
        conn.setReadTimeout(25000);
        conn.setInstanceFollowRedirects(false);
        conn.setUseCaches(false);
        boolean isGet = "GET".equalsIgnoreCase(method);
        conn.setRequestMethod(isGet ? "GET" : "POST");
        conn.setRequestProperty("Accept", "application/json, text/plain, */*");
        conn.setRequestProperty("Accept-Encoding", "identity");
        conn.setRequestProperty("User-Agent", USER_AGENT);
        String cookie = prefs.getString("cookie", "");
        if (cookie.length() > 0) conn.setRequestProperty("Cookie", cookie);
        if (csrf != null && csrf.length() > 0) conn.setRequestProperty("X-CSRF-Token", csrf);
        if (!isGet) {
            conn.setDoOutput(true);
            conn.setRequestProperty("Content-Type", "application/json; charset=utf-8");
            byte[] bytes = (body == null ? "" : body).getBytes(StandardCharsets.UTF_8);
            conn.setFixedLengthStreamingMode(bytes.length);
            OutputStream os = conn.getOutputStream();
            os.write(bytes);
            os.flush();
            os.close();
        }

        int status = conn.getResponseCode();
        captureSessionCookie(conn);

        InputStream in = (status >= 200 && status < 400) ? conn.getInputStream() : conn.getErrorStream();
        String text = readAll(in);
        conn.disconnect();

        JSONObject outer = new JSONObject();
        outer.put("status", status);
        outer.put("body", text == null ? "" : text);
        return outer.toString();
    }

    private static String readAll(InputStream in) throws Exception {
        if (in == null) return "";
        try {
            ByteArrayOutputStream bos = new ByteArrayOutputStream();
            byte[] buf = new byte[8192];
            int n;
            while ((n = in.read(buf)) > 0) bos.write(buf, 0, n);
            return bos.toString("UTF-8");
        } finally {
            try { in.close(); } catch (Exception ignored) { }
        }
    }
}