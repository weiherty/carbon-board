package com.carbonleague.board;

import android.annotation.SuppressLint;
import android.app.Activity;
import android.content.ActivityNotFoundException;
import android.content.ClipData;
import android.content.ContentValues;
import android.content.Context;
import android.content.Intent;
import android.content.SharedPreferences;
import android.content.pm.PackageInfo;
import android.content.pm.PackageManager;
import android.content.pm.Signature;
import android.content.pm.SigningInfo;
import android.database.Cursor;
import android.graphics.Color;
import android.graphics.drawable.GradientDrawable;
import android.graphics.Insets;
import android.content.res.Configuration;
import android.net.Uri;
import android.net.http.SslCertificate;
import android.net.http.SslError;
import android.os.Build;
import android.os.Bundle;
import android.os.Environment;
import android.os.Handler;
import android.os.Looper;
import android.os.SystemClock;
import android.provider.MediaStore;
import android.provider.OpenableColumns;
import android.provider.Settings;
import android.util.Base64;
import android.util.Log;
import android.util.TypedValue;
import android.view.Gravity;
import android.view.View;
import android.view.WindowInsets;
import android.view.WindowInsetsController;
import android.webkit.ConsoleMessage;
import android.webkit.CookieManager;
import android.webkit.JavascriptInterface;
import android.webkit.SslErrorHandler;
import android.webkit.ValueCallback;
import android.webkit.WebChromeClient;
import android.webkit.WebResourceError;
import android.webkit.WebResourceRequest;
import android.webkit.WebResourceResponse;
import android.webkit.WebSettings;
import android.webkit.WebView;
import android.webkit.WebViewClient;
import android.widget.FrameLayout;
import android.widget.TextView;
import android.window.OnBackInvokedCallback;
import android.window.OnBackInvokedDispatcher;

import org.json.JSONArray;
import org.json.JSONObject;

import java.io.ByteArrayInputStream;
import java.io.ByteArrayOutputStream;
import java.io.Closeable;
import java.io.File;
import java.io.FileInputStream;
import java.io.FileOutputStream;
import java.io.InputStream;
import java.io.OutputStream;
import java.net.HttpURLConnection;
import java.net.Proxy;
import java.net.URL;
import java.net.URLDecoder;
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.security.cert.Certificate;
import java.security.cert.CertificateFactory;
import java.security.cert.X509Certificate;
import java.util.ArrayList;
import java.util.Collections;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.regex.Pattern;
import java.util.zip.GZIPInputStream;

import javax.net.ssl.HostnameVerifier;
import javax.net.ssl.HttpsURLConnection;
import javax.net.ssl.SSLSession;
import javax.net.ssl.SSLSocketFactory;

/**
 * 碳榜 · Carbon League 策略成绩看板
 * 原生外壳：WebView 渲染本地页面，网络请求经 JS Bridge 走系统 HTTPS 客户端
 * （官网使用内部 CA 签发证书，这里仅信任随包内置 CA 并校验证书与主机名）。
 */
public class MainActivity extends Activity {
    private static final String TAG = "CarbonBoard";
    private static final String BASE = "https://117.72.210.134";
    private static final String USER_AGENT = "Mozilla/5.0 (Linux; Android) CarbonBoard/" + BuildConfig.VERSION_NAME;
    private static final Pattern AVATAR_PATH = Pattern.compile("^/avatars/[0-9a-f]{64}\\.png$");
    private static final String UPDATE_REPO = "weiherty/carbon-board";
    private static final String UPDATE_API_URL = "https://api.github.com/repos/" + UPDATE_REPO + "/releases/latest";
    private static final String UPDATE_RELEASE_URL = "https://github.com/" + UPDATE_REPO + "/releases/latest";
    private static final String UPDATE_APK_URL = "https://github.com/" + UPDATE_REPO + "/releases/latest/download/CarbonBoard.apk";
    private static final String UPDATE_ASSET_NAME = "CarbonBoard.apk";
    private static final long UPDATE_MAX_BYTES = 120L * 1024L * 1024L;
    private static final int REQ_PICK_STRATEGY_FILE = 4107;
    private static final long STRATEGY_SOURCE_MAX_BYTES = 20L * 1024L * 1024L;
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
    private final ConcurrentHashMap<String, String> updateResults = new ConcurrentHashMap<>();
    private final ConcurrentHashMap<String, String> downloadResults = new ConcurrentHashMap<>();
    private final Object updateDownloadLock = new Object();
    private volatile String updateDownloadUrl = UPDATE_APK_URL;
    private volatile String updateExpectedSha256 = "";
    private volatile boolean pendingInstallAfterPermission = false;
    private Object backCallback;
    private String pendingPickId;
    private final Object selectedFileLock = new Object();
    private String selectedFileHandle;
    private String selectedFileName;
    private byte[] selectedFileBytes;
    private long selectedFileSeq;
    private final Object antibotLock = new Object();
    private AntibotTicket cachedAntibotTicket;
    private volatile List<X509Certificate> officialCas;
    private SSLSocketFactory officialSocketFactory;
    private FrameLayout replayOverlay;
    private WebView replayWebView;
    private TextView replayTitleView;
    private TextView replayLoadingView;
    private boolean replayHadError = false;
    private int replayRequestSeq = 0;
    private String lastReplayGame = "";
    private String lastReplayMatchId = "";
    private int lastReplayGameNo = 1;
    private int lastReplayStep = 0;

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
        ws.setAllowFileAccess(false);
        ws.setAllowContentAccess(false);
        ws.setSupportZoom(false);
        ws.setBuiltInZoomControls(false);
        ws.setDisplayZoomControls(false);
        ws.setTextZoom(100);
        ws.setCacheMode(WebSettings.LOAD_DEFAULT);
        ws.setMediaPlaybackRequiresUserGesture(true);
        ws.setUserAgentString(ws.getUserAgentString() + " CarbonBoard/" + BuildConfig.VERSION_NAME);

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
        applyEdgeToEdgeInsets(root);
        applySystemBars(startupDark);
        registerBackCallback();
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
        if (Build.VERSION.SDK_INT >= 30) {
            WindowInsetsController controller = getWindow().getInsetsController();
            if (controller != null) {
                int mask = WindowInsetsController.APPEARANCE_LIGHT_STATUS_BARS
                        | WindowInsetsController.APPEARANCE_LIGHT_NAVIGATION_BARS;
                controller.setSystemBarsAppearance(dark ? 0 : mask, mask);
            }
            return;
        }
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

    /**
     * Android 15（API 35）起 targetSdk 35+ 会强制边到边显示；Android 17（targetSdk 37）同样适用。
     * 这里把系统栏 / 刘海 / 输入法占用的区域作为根容器内边距，避免顶栏和底部内容被系统栏遮挡。
     */
    private void applyEdgeToEdgeInsets(final FrameLayout root) {
        if (Build.VERSION.SDK_INT < 35) return;
        getWindow().setDecorFitsSystemWindows(false);
        root.setOnApplyWindowInsetsListener(new View.OnApplyWindowInsetsListener() {
            @Override
            public WindowInsets onApplyWindowInsets(View v, WindowInsets insets) {
                Insets bars = insets.getInsets(WindowInsets.Type.systemBars()
                        | WindowInsets.Type.displayCutout()
                        | WindowInsets.Type.ime());
                v.setPadding(bars.left, bars.top, bars.right, bars.bottom);
                return WindowInsets.CONSUMED;
            }
        });
        root.requestApplyInsets();
    }

    @Override
    protected void onResume() {
        super.onResume();
        resumePendingInstallIfAllowed();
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

    private void registerBackCallback() {
        if (Build.VERSION.SDK_INT < 33) return;
        OnBackInvokedCallback callback = new OnBackInvokedCallback() {
            @Override
            public void onBackInvoked() {
                handleBackPressed();
            }
        };
        getOnBackInvokedDispatcher().registerOnBackInvokedCallback(
                OnBackInvokedDispatcher.PRIORITY_DEFAULT, callback);
        backCallback = callback;
    }

    /**
     * Android 16+ 对 targetSdk 36+ 默认启用预测性返回，系统不再调用 onBackPressed()。
     * API 33+ 通过 OnBackInvokedCallback 接管返回，旧系统继续走 onBackPressed()。
     */
    private void handleBackPressed() {
        if (replayOverlay != null && replayOverlay.getVisibility() == View.VISIBLE) {
            closeReplayOverlay();
            return;
        }
        if (webView == null) {
            finish();
            return;
        }
        webView.evaluateJavascript("(window.__handleBack && window.__handleBack()) === true",
                new ValueCallback<String>() {
                    @Override
                    public void onReceiveValue(String value) {
                        if (!"true".equals(value)) finish();
                    }
                });
    }

    @Override
    public void onBackPressed() {
        handleBackPressed();
    }

    @Override
    protected void onDestroy() {
        if (Build.VERSION.SDK_INT >= 33 && backCallback != null) {
            getOnBackInvokedDispatcher().unregisterOnBackInvokedCallback(
                    (OnBackInvokedCallback) backCallback);
            backCallback = null;
        }
        main.removeCallbacksAndMessages(null);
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
        updateResults.clear();
        pendingInstallAfterPermission = false;
        if (webView != null) {
            webView.removeJavascriptInterface("Native");
            webView.stopLoading();
            webView.setWebChromeClient(null);
            webView.setWebViewClient(null);
            if (rootView != null) rootView.removeView(webView);
            webView.destroy();
            webView = null;
        }
        if (replayWebView != null) {
            replayWebView.stopLoading();
            replayWebView.setWebChromeClient(null);
            replayWebView.setWebViewClient(null);
            if (replayOverlay != null) replayOverlay.removeView(replayWebView);
            replayWebView.destroy();
            replayWebView = null;
        }
        if (replayOverlay != null) {
            if (rootView != null) rootView.removeView(replayOverlay);
            replayOverlay = null;
        }
        replayTitleView = null;
        replayLoadingView = null;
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
                        String detail = describeError(e);
                        String tlsError = OfficialTls.takeLastError();
                        if (tlsError != null && tlsError.length() > 0) detail += " | " + tlsError;
                        wrapper = errorWrapper("网络连接失败(v" + BuildConfig.VERSION_NAME + ")：" + limit(detail, 360));
                        Log.w(TAG, "http error: " + e, e);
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
                                       final String description, final String isPublic, final String csrf,
                                       final String game, final String tankType) {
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
                        runStrategyUpload(id, bytes, filename, name, description, isPublic, csrf, game, tankType);
                    }
                }
            });
        }

        @JavascriptInterface
        public void uploadStrategyPaste(final String id, final String code, final String name,
                                        final String description, final String isPublic, final String csrf,
                                        final String game, final String tankType) {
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
                        runStrategyUpload(id, bytes, StrategyUpload.defaultPasteFilename(game), name, description,
                                isPublic, csrf, game, tankType);
                    }
                }
            });
        }

        @JavascriptInterface
        public void downloadStrategySource(final String id, final String game, final String strategyId,
                                           final String strategyName) {
            if (id == null || !id.matches("[A-Za-z0-9_]{1,40}")) return;
            io.execute(new Runnable() {
                @Override
                public void run() {
                    String result;
                    try {
                        result = downloadStrategySourceInternal(game, strategyId, strategyName);
                    } catch (Exception e) {
                        Log.w(TAG, "strategy source download failed: " + e, e);
                        result = strategyDownloadError("network", "下载失败，请检查网络后重试");
                    }
                    downloadResults.put(id, result);
                    main.post(new Runnable() {
                        @Override
                        public void run() {
                            if (webView != null) {
                                webView.evaluateJavascript(
                                        "window.__nativeStrategyDownloadDone && window.__nativeStrategyDownloadDone('" + id + "')", null);
                            }
                        }
                    });
                }
            });
        }

        @JavascriptInterface
        public String takeStrategyDownloadResult(String id) {
            if (id == null) return strategyDownloadError("bad_id", "下载失败，请重试");
            String s = downloadResults.remove(id);
            return s != null ? s : strategyDownloadError("no_result", "下载失败，请重试");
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
        public void checkUpdate(final String id) {
            if (id == null || !id.matches("[A-Za-z0-9_]{1,40}")) return;
            io.execute(new Runnable() {
                @Override
                public void run() {
                    completeUpdateRequest(id, fetchLatestRelease());
                }
            });
        }

        @JavascriptInterface
        public void downloadUpdate(final String id) {
            if (id == null || !id.matches("[A-Za-z0-9_]{1,40}")) return;
            io.execute(new Runnable() {
                @Override
                public void run() {
                    completeUpdateRequest(id, downloadUpdateApk(id));
                }
            });
        }

        @JavascriptInterface
        public void installUpdate(final String id) {
            if (id == null || !id.matches("[A-Za-z0-9_]{1,40}")) return;
            main.post(new Runnable() {
                @Override
                public void run() {
                    String result;
                    File apk = updateApkFile();
                    PackageInfo archive = inspectUpdateArchive(apk);
                    if (!apk.exists() || apk.length() == 0) {
                        result = updateError("no_file", "安装包尚未下载，请重新下载更新");
                    } else if (archive == null) {
                        result = updateError("invalid_apk", "安装包校验失败，请重新下载更新");
                    } else if (Build.VERSION.SDK_INT >= 26 && !getPackageManager().canRequestPackageInstalls()) {
                        pendingInstallAfterPermission = true;
                        if (openUnknownSourcesSettings()) {
                            result = updateError("permission_required", "请允许本应用安装未知应用，返回后会自动继续安装");
                        } else {
                            pendingInstallAfterPermission = false;
                            result = updateError("settings_unavailable", "无法打开安装权限设置，请在系统设置中允许安装未知应用");
                        }
                    } else if (launchApkInstaller()) {
                        result = updateInstallStarted();
                    } else {
                        result = updateError("install_failed", "无法调起系统安装器，请重试");
                    }
                    completeUpdateRequest(id, result);
                }
            });
        }

        @JavascriptInterface
        public String takeUpdateResult(String id) {
            if (id == null) return updateError("bad_id", "更新服务不可用");
            String s = updateResults.remove(id);
            return s != null ? s : updateError("no_result", "更新服务不可用");
        }

        @JavascriptInterface
        public String appVersion() {
            return BuildConfig.VERSION_NAME;
        }

        @JavascriptInterface
        public void openUrl(String url) {
            try {
                if (url == null) return;
                Uri uri = Uri.parse(url);
                String scheme = uri.getScheme();
                if ("http".equalsIgnoreCase(scheme) || "https".equalsIgnoreCase(scheme)) {
                    Intent i = new Intent(Intent.ACTION_VIEW, uri);
                    i.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK);
                    MainActivity.this.startActivity(i);
                }
            } catch (Exception e) {
                Log.w(TAG, "openUrl failed", e);
            }
        }

        @JavascriptInterface
        public void openReplay(final String game, final String matchId, final double gameNo, final double step) {
            runOnUiThread(new Runnable() {
                @Override
                public void run() {
                    try {
                        openReplayOverlay(game, matchId, (int) gameNo, (int) step);
                    } catch (Exception e) {
                        Log.w(TAG, "openReplay failed", e);
                    }
                }
            });
        }
    }

    private void completeUpdateRequest(final String id, String result) {
        updateResults.put(id, result == null ? updateError("unknown", "更新服务异常，请重试") : result);
        main.post(new Runnable() {
            @Override
            public void run() {
                if (webView != null) {
                    webView.evaluateJavascript(
                            "window.__nativeUpdateDone && window.__nativeUpdateDone('" + id + "')", null);
                }
            }
        });
    }

    private void notifyUpdateProgress(final String id, final int percent) {
        main.post(new Runnable() {
            @Override
            public void run() {
                if (webView != null) {
                    webView.evaluateJavascript(
                            "window.__nativeUpdateProgress && window.__nativeUpdateProgress('"
                                    + id + "'," + percent + ")", null);
                }
            }
        });
    }

    private void notifyUpdateEvent(final String event) {
        if (event == null) return;
        main.post(new Runnable() {
            @Override
            public void run() {
                if (webView != null) {
                    webView.evaluateJavascript(
                            "window.__nativeUpdateEvent && window.__nativeUpdateEvent('" + event + "')", null);
                }
            }
        });
    }

    private static final class NoApkAssetException extends Exception {
        NoApkAssetException(String message) {
            super(message);
        }
    }

    private String fetchLatestRelease() {
        updateExpectedSha256 = "";
        try {
            return fetchLatestReleaseFromApi();
        } catch (NoApkAssetException e) {
            Log.w(TAG, "latest release has no APK asset: " + e);
            return updateError("no_asset", "最新版本暂未提供 APK 下载");
        } catch (Exception e) {
            Log.w(TAG, "GitHub API check failed: " + e);
        }
        try {
            return fetchLatestReleaseFromRedirect();
        } catch (Exception e) {
            Log.w(TAG, "GitHub release redirect check failed: " + e);
            return updateError("network", "检查更新失败，请检查网络后重试");
        }
    }

    private String fetchLatestReleaseFromApi() throws Exception {
        HttpURLConnection conn = null;
        try {
            conn = (HttpURLConnection) new URL(UPDATE_API_URL).openConnection();
            conn.setConnectTimeout(12000);
            conn.setReadTimeout(20000);
            conn.setInstanceFollowRedirects(true);
            conn.setUseCaches(false);
            conn.setRequestMethod("GET");
            conn.setRequestProperty("Accept", "application/vnd.github+json");
            conn.setRequestProperty("X-GitHub-Api-Version", "2022-11-28");
            conn.setRequestProperty("Accept-Encoding", "identity");
            conn.setRequestProperty("User-Agent", USER_AGENT);
            int status = conn.getResponseCode();
            InputStream in = (status >= 200 && status < 300) ? conn.getInputStream() : conn.getErrorStream();
            String text = readAll(in);
            if (status != 200) throw new Exception("GitHub API HTTP " + status);
            JSONObject data = new JSONObject(text == null || text.length() == 0 ? "{}" : text);
            String tag = data.optString("tag_name", "");
            String latestVersion = normalizeVersion(tag);
            if (latestVersion.length() == 0) throw new Exception("missing release tag");
            String htmlUrl = data.optString("html_url", UPDATE_RELEASE_URL);
            if (htmlUrl.length() == 0 || !htmlUrl.startsWith("https://github.com/" + UPDATE_REPO + "/releases/")) {
                htmlUrl = UPDATE_RELEASE_URL;
            }
            String notes = data.optString("body", "");
            String publishedAt = data.optString("published_at", "");
            String assetUrl = "";
            long apkSize = 0;
            String assetDigest = "";
            JSONArray assets = data.optJSONArray("assets");
            if (assets != null) {
                for (int i = 0; i < assets.length(); i++) {
                    JSONObject asset = assets.optJSONObject(i);
                    if (asset == null) continue;
                    String name = asset.optString("name", "");
                    String url = asset.optString("browser_download_url", "");
                    if (UPDATE_ASSET_NAME.equals(name)) {
                        if (isAllowedAssetUrl(url)) {
                            assetUrl = url;
                            apkSize = asset.optLong("size", 0);
                            assetDigest = asset.optString("digest", "");
                        }
                        break;
                    }
                    if (assetUrl.length() == 0
                            && name.toLowerCase(Locale.ROOT).endsWith(".apk")
                            && isAllowedAssetUrl(url)) {
                        assetUrl = url;
                        apkSize = asset.optLong("size", 0);
                        assetDigest = asset.optString("digest", "");
                    }
                }
            }
            if (assetUrl.length() == 0) throw new NoApkAssetException("missing CarbonBoard.apk");
            updateDownloadUrl = assetUrl;
            updateExpectedSha256 = normalizeSha256Digest(assetDigest);
            JSONObject out = new JSONObject();
            String currentVersion = currentVersionName();
            out.put("ok", true);
            out.put("currentVersion", currentVersion);
            out.put("latestVersion", latestVersion);
            out.put("tagName", tag == null ? "" : tag.trim());
            out.put("hasUpdate", compareVersions(latestVersion, currentVersion) > 0);
            out.put("apkSize", Math.max(0L, apkSize));
            out.put("apkSha256", updateExpectedSha256);
            out.put("htmlUrl", htmlUrl);
            out.put("notes", notes == null ? "" : notes);
            out.put("publishedAt", publishedAt == null ? "" : publishedAt);
            appendDownloadedState(out, latestVersion);
            return out.toString();
        } finally {
            if (conn != null) conn.disconnect();
        }
    }

    private String fetchLatestReleaseFromRedirect() throws Exception {
        HttpURLConnection conn = null;
        try {
            conn = (HttpURLConnection) new URL(UPDATE_RELEASE_URL).openConnection();
            conn.setConnectTimeout(12000);
            conn.setReadTimeout(20000);
            conn.setInstanceFollowRedirects(false);
            conn.setUseCaches(false);
            conn.setRequestMethod("GET");
            conn.setRequestProperty("Accept", "text/html");
            conn.setRequestProperty("Accept-Encoding", "identity");
            conn.setRequestProperty("User-Agent", USER_AGENT);
            int status = conn.getResponseCode();
            String location = conn.getHeaderField("Location");
            if (status < 300 || status >= 400 || location == null || location.length() == 0) {
                throw new Exception("unexpected release redirect HTTP " + status);
            }
            if (!location.startsWith("https://github.com/" + UPDATE_REPO + "/releases/tag/")) {
                throw new Exception("unexpected release redirect target");
            }
            int marker = location.indexOf("/releases/tag/");
            String tag = location.substring(marker + "/releases/tag/".length());
            int hash = tag.indexOf('#');
            if (hash >= 0) tag = tag.substring(0, hash);
            int query = tag.indexOf('?');
            if (query >= 0) tag = tag.substring(0, query);
            try {
                tag = URLDecoder.decode(tag, "UTF-8");
            } catch (Exception ignored) { }
            String latestVersion = normalizeVersion(tag);
            if (latestVersion.length() == 0) throw new Exception("missing release tag");
            updateDownloadUrl = UPDATE_APK_URL;
            updateExpectedSha256 = "";
            JSONObject out = new JSONObject();
            String currentVersion = currentVersionName();
            out.put("ok", true);
            out.put("currentVersion", currentVersion);
            out.put("latestVersion", latestVersion);
            out.put("tagName", tag);
            out.put("hasUpdate", compareVersions(latestVersion, currentVersion) > 0);
            out.put("apkSize", 0);
            out.put("apkSha256", "");
            out.put("htmlUrl", UPDATE_RELEASE_URL);
            out.put("notes", "");
            out.put("publishedAt", "");
            appendDownloadedState(out, latestVersion);
            return out.toString();
        } finally {
            if (conn != null) conn.disconnect();
        }
    }

    private String downloadUpdateApk(String id) {
        synchronized (updateDownloadLock) {
            File dir = new File(getFilesDir(), "updates");
            if (!dir.exists() && !dir.mkdirs()) {
                return updateError("storage", "设备存储不可用，无法下载更新");
            }
            File part = new File(dir, UpdateApkProvider.APK_NAME + ".part");
            File dest = updateApkFile();
            if (part.exists()) part.delete();
            HttpURLConnection conn = null;
            InputStream in = null;
            FileOutputStream fos = null;
            try {
                String url = updateDownloadUrl;
                if (!isAllowedAssetUrl(url)) url = UPDATE_APK_URL;
                conn = (HttpURLConnection) new URL(url).openConnection();
                conn.setConnectTimeout(15000);
                conn.setReadTimeout(30000);
                conn.setInstanceFollowRedirects(true);
                conn.setUseCaches(false);
                conn.setRequestMethod("GET");
                conn.setRequestProperty("Accept", "application/octet-stream");
                conn.setRequestProperty("Accept-Encoding", "identity");
                conn.setRequestProperty("User-Agent", USER_AGENT);
                int status = conn.getResponseCode();
                if (status != 200) {
                    return updateError("download_failed", "下载更新失败（HTTP " + status + "）");
                }
                long total = conn.getContentLengthLong();
                if (total > UPDATE_MAX_BYTES) {
                    return updateError("too_large", "安装包超过 120 MB，已取消下载");
                }
                in = conn.getInputStream();
                fos = new FileOutputStream(part);
                byte[] buf = new byte[16384];
                long done = 0;
                int n;
                int lastPct = -1;
                long lastNotify = 0;
                while ((n = in.read(buf)) > 0) {
                    done += n;
                    if (done > UPDATE_MAX_BYTES) {
                        closeQuietly(fos);
                        fos = null;
                        return updateError("too_large", "安装包超过 120 MB，已取消下载");
                    }
                    fos.write(buf, 0, n);
                    if (total > 0) {
                        int pct = (int) Math.min(100L, done * 100L / total);
                        long now = SystemClock.elapsedRealtime();
                        if (pct != lastPct && (pct == 100 || now - lastNotify >= 150L)) {
                            notifyUpdateProgress(id, pct);
                            lastPct = pct;
                            lastNotify = now;
                        }
                    }
                }
                fos.flush();
                closeQuietly(fos);
                fos = null;
                closeQuietly(in);
                in = null;
                if (done < 1024 || !isZipApk(part)) {
                    return updateError("invalid_apk", "下载的安装包校验失败，请重试");
                }
                String expectedSha = updateExpectedSha256;
                if (expectedSha != null && expectedSha.length() > 0
                        && !expectedSha.equalsIgnoreCase(fileSha256(part))) {
                    return updateError("invalid_apk", "下载的安装包哈希校验失败，请重试");
                }
                PackageInfo archive = inspectUpdateArchive(part);
                if (archive == null) {
                    return updateError("invalid_apk", "下载的安装包校验失败，请重试");
                }
                if (dest.exists() && !dest.delete()) {
                    return updateError("storage", "无法替换旧的安装包，请重试");
                }
                boolean saved = part.renameTo(dest);
                if (!saved) {
                    saved = copyFile(part, dest);
                    if (saved) part.delete();
                }
                if (!saved) {
                    return updateError("storage", "无法保存安装包，请重试");
                }
                notifyUpdateProgress(id, 100);
                JSONObject out = new JSONObject();
                out.put("ok", true);
                out.put("size", dest.length());
                out.put("version", archive.versionName == null ? "" : archive.versionName);
                return out.toString();
            } catch (Exception e) {
                Log.w(TAG, "download update failed: " + e);
                return updateError("network", "下载更新失败，请检查网络后重试");
            } finally {
                closeQuietly(fos);
                closeQuietly(in);
                if (conn != null) conn.disconnect();
                if (part.exists()) part.delete();
            }
        }
    }

    private File updateApkFile() {
        return new File(new File(getFilesDir(), "updates"), UpdateApkProvider.APK_NAME);
    }

    private void appendDownloadedState(JSONObject out, String latestVersion) throws Exception {
        File dest = updateApkFile();
        PackageInfo info = inspectUpdateArchive(dest);
        if (info != null) {
            String downloadedVersion = normalizeVersion(info.versionName);
            if (downloadedVersion.length() > 0
                    && compareVersions(downloadedVersion, latestVersion) == 0) {
                out.put("downloaded", true);
                out.put("downloadedVersion", downloadedVersion);
                out.put("downloadedSize", dest.length());
                return;
            }
        }
        out.put("downloaded", false);
    }

    private String normalizeSha256Digest(String digest) {
        if (digest == null) return "";
        String d = digest.trim();
        if (d.toLowerCase(Locale.ROOT).startsWith("sha256:")) {
            d = d.substring("sha256:".length()).trim();
        }
        if (d.length() != 64) return "";
        for (int i = 0; i < d.length(); i++) {
            char c = d.charAt(i);
            boolean hex = (c >= '0' && c <= '9') || (c >= 'a' && c <= 'f') || (c >= 'A' && c <= 'F');
            if (!hex) return "";
        }
        return d.toLowerCase(Locale.ROOT);
    }

    private PackageInfo inspectUpdateArchive(File apk) {
        if (apk == null || !apk.exists() || apk.length() < 1024 || !isZipApk(apk)) return null;
        PackageInfo archive;
        try {
            PackageManager pm = getPackageManager();
            if (Build.VERSION.SDK_INT >= 33) {
                archive = pm.getPackageArchiveInfo(apk.getAbsolutePath(),
                        PackageManager.PackageInfoFlags.of(PackageManager.GET_SIGNING_CERTIFICATES));
            } else if (Build.VERSION.SDK_INT >= 28) {
                archive = pm.getPackageArchiveInfo(apk.getAbsolutePath(),
                        PackageManager.GET_SIGNING_CERTIFICATES);
            } else {
                archive = pm.getPackageArchiveInfo(apk.getAbsolutePath(),
                        PackageManager.GET_SIGNATURES);
            }
        } catch (Exception e) {
            Log.w(TAG, "parse update apk failed", e);
            return null;
        }
        if (archive == null || archive.packageName == null
                || !getPackageName().equals(archive.packageName)) {
            return null;
        }
        long archiveCode = Build.VERSION.SDK_INT >= 28
                ? archive.getLongVersionCode() : archive.versionCode;
        if (archiveCode <= currentVersionCode()) return null;
        if (!hasSameUpdateSigner(archive)) return null;
        return archive;
    }

    private PackageInfo currentPackageInfoForSigning() throws Exception {
        PackageManager pm = getPackageManager();
        if (Build.VERSION.SDK_INT >= 33) {
            return pm.getPackageInfo(getPackageName(),
                    PackageManager.PackageInfoFlags.of(PackageManager.GET_SIGNING_CERTIFICATES));
        }
        if (Build.VERSION.SDK_INT >= 28) {
            return pm.getPackageInfo(getPackageName(), PackageManager.GET_SIGNING_CERTIFICATES);
        }
        return pm.getPackageInfo(getPackageName(), PackageManager.GET_SIGNATURES);
    }

    private boolean hasSameUpdateSigner(PackageInfo archive) {
        try {
            List<String> incoming = signerDigests(archive);
            List<String> current = signerDigests(currentPackageInfoForSigning());
            if (incoming.isEmpty() || current.isEmpty()) return false;
            for (String digest : incoming) {
                if (current.contains(digest)) return true;
            }
        } catch (Exception e) {
            Log.w(TAG, "compare update signer failed: " + e);
        }
        return false;
    }

    private static List<String> signerDigests(PackageInfo info) {
        if (info == null) return Collections.emptyList();
        List<String> out = new ArrayList<>();
        Signature[] signatures = null;
        if (Build.VERSION.SDK_INT >= 28) {
            try {
                SigningInfo signingInfo = info.signingInfo;
                if (signingInfo != null) {
                    signatures = signingInfo.hasMultipleSigners()
                            ? signingInfo.getApkContentsSigners()
                            : signingInfo.getSigningCertificateHistory();
                }
            } catch (Exception e) {
                signatures = null;
            }
        }
        if ((signatures == null || signatures.length == 0) && info.signatures != null) {
            signatures = info.signatures;
        }
        if (signatures == null) return out;
        try {
            MessageDigest md = MessageDigest.getInstance("SHA-256");
            for (Signature sig : signatures) {
                if (sig == null) continue;
                md.reset();
                byte[] digest = md.digest(sig.toByteArray());
                StringBuilder sb = new StringBuilder(digest.length * 2);
                for (byte b : digest) {
                    sb.append(String.format(Locale.ROOT, "%02x", b & 0xFF));
                }
                out.add(sb.toString());
            }
        } catch (Exception e) {
            Log.w(TAG, "hash signer failed: " + e);
        }
        return out;
    }

    private static String fileSha256(File file) {
        FileInputStream in = null;
        try {
            in = new FileInputStream(file);
            MessageDigest md = MessageDigest.getInstance("SHA-256");
            byte[] buf = new byte[16384];
            int n;
            while ((n = in.read(buf)) > 0) md.update(buf, 0, n);
            byte[] digest = md.digest();
            StringBuilder sb = new StringBuilder(digest.length * 2);
            for (byte b : digest) sb.append(String.format(Locale.ROOT, "%02x", b & 0xFF));
            return sb.toString();
        } catch (Exception e) {
            return "";
        } finally {
            closeQuietly(in);
        }
    }

    private static boolean isAllowedAssetUrl(String url) {
        if (url == null) return false;
        if (!url.startsWith("https://github.com/" + UPDATE_REPO + "/releases/download/")) return false;
        return !url.contains("..") && !url.contains("\n") && !url.contains("\r");
    }

    private static boolean isZipApk(File file) {
        FileInputStream fis = null;
        try {
            fis = new FileInputStream(file);
            byte[] h = new byte[4];
            if (fis.read(h) != 4) return false;
            return h[0] == 'P' && h[1] == 'K' && (h[2] == 3 || h[2] == 5 || h[2] == 7);
        } catch (Exception e) {
            return false;
        } finally {
            closeQuietly(fis);
        }
    }

    private static boolean copyFile(File src, File dest) {
        FileInputStream fis = null;
        FileOutputStream fos = null;
        try {
            fis = new FileInputStream(src);
            fos = new FileOutputStream(dest);
            byte[] buf = new byte[16384];
            int n;
            while ((n = fis.read(buf)) > 0) fos.write(buf, 0, n);
            fos.flush();
            return true;
        } catch (Exception e) {
            if (dest.exists()) dest.delete();
            return false;
        } finally {
            closeQuietly(fis);
            closeQuietly(fos);
        }
    }

    private static void closeQuietly(Closeable c) {
        if (c == null) return;
        try { c.close(); } catch (Exception ignored) { }
    }

    private long currentVersionCode() {
        try {
            PackageInfo info = getPackageManager().getPackageInfo(getPackageName(), 0);
            return Build.VERSION.SDK_INT >= 28 ? info.getLongVersionCode() : info.versionCode;
        } catch (Exception e) {
            return 0;
        }
    }

    private String currentVersionName() {
        try {
            PackageInfo info = getPackageManager().getPackageInfo(getPackageName(), 0);
            if (info.versionName != null && info.versionName.length() > 0) return info.versionName;
        } catch (Exception e) {
            Log.w(TAG, "read current version failed", e);
        }
        return BuildConfig.VERSION_NAME;
    }

    private static String normalizeVersion(String tag) {
        if (tag == null) return "";
        java.util.regex.Matcher m = Pattern.compile("(\\d+(?:\\.\\d+)*)").matcher(tag.trim());
        return m.find() ? m.group(1) : "";
    }

    private static int compareVersions(String left, String right) {
        String[] a = left == null ? new String[0] : left.split("\\.");
        String[] b = right == null ? new String[0] : right.split("\\.");
        int n = Math.max(a.length, b.length);
        for (int i = 0; i < n; i++) {
            int av = i < a.length ? parseLeadingInt(a[i]) : 0;
            int bv = i < b.length ? parseLeadingInt(b[i]) : 0;
            if (av != bv) return av < bv ? -1 : 1;
        }
        return 0;
    }

    private static int parseLeadingInt(String s) {
        if (s == null) return 0;
        int i = 0;
        while (i < s.length() && Character.isDigit(s.charAt(i))) i++;
        if (i == 0) return 0;
        try {
            return Integer.parseInt(s.substring(0, i));
        } catch (Exception e) {
            return 0;
        }
    }

    private void resumePendingInstallIfAllowed() {
        if (!pendingInstallAfterPermission) return;
        if (Build.VERSION.SDK_INT >= 26 && !getPackageManager().canRequestPackageInstalls()) return;
        pendingInstallAfterPermission = false;
        if (launchApkInstaller()) notifyUpdateEvent("installer");
        else notifyUpdateEvent("install_error");
    }

    private boolean openUnknownSourcesSettings() {
        if (Build.VERSION.SDK_INT < 26) return true;
        try {
            Intent intent = new Intent(Settings.ACTION_MANAGE_UNKNOWN_APP_SOURCES,
                    Uri.parse("package:" + getPackageName()));
            startActivity(intent);
            return true;
        } catch (Exception e) {
            Log.w(TAG, "open unknown sources settings failed", e);
            try {
                startActivity(new Intent(Settings.ACTION_SECURITY_SETTINGS));
                return true;
            } catch (Exception e2) {
                Log.w(TAG, "open security settings failed", e2);
                return false;
            }
        }
    }

    private boolean launchApkInstaller() {
        File apk = updateApkFile();
        if (!apk.exists() || apk.length() == 0) return false;
        try {
            Uri uri = UpdateApkProvider.uriFor(this);
            Intent intent = new Intent(Intent.ACTION_VIEW);
            intent.setDataAndType(uri, "application/vnd.android.package-archive");
            intent.setClipData(ClipData.newRawUri("apk", uri));
            intent.addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION);
            startActivity(intent);
            return true;
        } catch (Exception e) {
            Log.w(TAG, "launch apk installer failed", e);
            return false;
        }
    }

    private static String updateError(String code, String message) {
        try {
            JSONObject obj = new JSONObject();
            obj.put("ok", false);
            obj.put("code", code == null ? "unknown" : code);
            if (message != null) obj.put("message", message);
            return obj.toString();
        } catch (Exception e) {
            return "{\"ok\":false,\"code\":\"unknown\"}";
        }
    }

    private static String updateInstallStarted() {
        try {
            JSONObject obj = new JSONObject();
            obj.put("ok", true);
            obj.put("installer", true);
            return obj.toString();
        } catch (Exception e) {
            return "{\"ok\":true,\"installer\":true}";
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
                                   String description, String isPublic, String csrf,
                                   String game, String tankType) {
        try {
            String normalizedGame = StrategyUpload.normalizeGame(game);
            if (normalizedGame == null) {
                completeRequest(id, errorWrapper("不支持的提交游戏"));
                return;
            }
            String normalizedTankType = null;
            if ("tanks".equals(normalizedGame)) {
                normalizedTankType = StrategyUpload.normalizeTankType(tankType);
                if (normalizedTankType == null) {
                    completeRequest(id, errorWrapper("请选择有效的初始坦克型号"));
                    return;
                }
            }
            String wrapper = uploadCall(bytes, filename, name, description, flagEnabled(isPublic), csrf,
                    normalizedGame, normalizedTankType);
            completeRequest(id, wrapper);
        } catch (Exception e) {
            Log.w(TAG, "strategy upload failed: " + e);
            completeRequest(id, errorWrapper("上传失败，请检查网络后重试"));
        }
    }

    /**
     * 官网 TLS 只信任随 APK 内置的官网 CA/中间证书集合（Let's Encrypt GEN Y），由
     * {@link OfficialTls} 直接校验证书链和叶证书 SAN。SNI 为 IP 时返回 SAN=117.72.210.134
     * 的证书；未带 SNI 时返回同一套 CA 签发、SAN=default.domain 的默认证书。这里不依赖系统
     * TrustManagerFactory 与 NetworkSecurityConfig 的 CT 策略。GitHub 更新连接不经过这里，
     * 继续使用系统默认 CA 与 CT 校验。
     */
    private void applyTrust(HttpURLConnection conn) throws Exception {
        applyTrust(conn, true);
    }

    private void applyTrust(HttpURLConnection conn, boolean pinned) throws Exception {
        if (conn instanceof HttpsURLConnection) {
            HttpsURLConnection h = (HttpsURLConnection) conn;
            if (pinned) h.setSSLSocketFactory(getOfficialSocketFactory());
            // 两种链路都使用同一套校验：证书链必须落到内置官网 CA，且 SAN 仅允许官网固定名称。
            h.setHostnameVerifier(new OfficialHostnameVerifier());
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
        HttpURLConnection conn = (HttpURLConnection) url.openConnection(Proxy.NO_PROXY);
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
                              boolean isPublic, String csrf, String game, String tankType) throws Exception {
        String normalizedGame = StrategyUpload.normalizeGame(game);
        if (normalizedGame == null) throw new IllegalArgumentException("unsupported game");
        String normalizedTankType = null;
        if ("tanks".equals(normalizedGame)) {
            normalizedTankType = StrategyUpload.normalizeTankType(tankType);
            if (normalizedTankType == null) throw new IllegalArgumentException("invalid tank type");
        }
        AntibotTicket ticket = takeAntibotTicket(csrf);
        String boundary = StrategyUpload.newBoundary();
        byte[] payload = StrategyUpload.buildMultipart(boundary, normalizedGame, name, description, isPublic,
                normalizedTankType, ticket.token, ticket.solution, filename, fileBytes);
        URL url = new URL(BASE + StrategyUpload.submitPath(normalizedGame));
        HttpURLConnection conn = (HttpURLConnection) url.openConnection(Proxy.NO_PROXY);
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
        conn.setRequestProperty("Referer", BASE + StrategyUpload.pagePath(normalizedGame));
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

    /* ---------------- 策略源码下载 ---------------- */
    private static String strategyDownloadError(String code, String message) {
        try {
            JSONObject out = new JSONObject();
            out.put("ok", false);
            out.put("code", code == null ? "error" : code);
            out.put("error", message == null ? "下载失败，请稍后重试" : message);
            return out.toString();
        } catch (Exception e) {
            return "{\"ok\":false,\"code\":\"error\",\"error\":\"下载失败，请稍后重试\"}";
        }
    }

    private String downloadStrategySourceInternal(String game, String strategyId, String rawName) {
        String hostGame = ("mr".equals(game) || "microrts".equals(game)) ? "microrts" : game;
        String path;
        if ("carbon".equals(hostGame)) path = "/source/";
        else if ("tanks".equals(hostGame)) path = "/api/tanks/source/";
        else if ("microrts".equals(hostGame)) path = "/api/microrts/source/";
        else return strategyDownloadError("bad_game", "不支持的策略类型");
        if (strategyId == null || !strategyId.matches("^[0-9a-f]{32}$")) {
            return strategyDownloadError("bad_id", "策略信息无效，请刷新列表后重试");
        }
        final URL url;
        try {
            url = new URL(BASE + path + strategyId);
        } catch (Exception e) {
            return strategyDownloadError("bad_id", "策略信息无效，请刷新列表后重试");
        }
        try {
            try {
                return downloadStrategySourceOnce(url, hostGame, rawName, true);
            } catch (Exception pinnedError) {
                if (!isTlsFailure(pinnedError)) throw pinnedError;
                OfficialTls.takeLastError();
                try {
                    // 与 httpCall 一致：固定 CA 失败时回退系统证书工厂，HostnameVerifier 仍校验内置 CA 与官网 SAN。
                    return downloadStrategySourceOnce(url, hostGame, rawName, false);
                } catch (Exception platformError) {
                    Log.w(TAG, "source download pinned/platform failed: "
                            + describeError(pinnedError) + " | " + describeError(platformError));
                    return strategyDownloadError("network", "下载失败，请检查网络后重试");
                }
            }
        } catch (Exception e) {
            Log.w(TAG, "source download error: " + e, e);
            return strategyDownloadError("network", "下载失败，请检查网络后重试");
        }
    }

    private String downloadStrategySourceOnce(URL url, String game, String rawName, boolean pinned) throws Exception {
        HttpURLConnection conn = null;
        try {
            conn = (HttpURLConnection) url.openConnection(Proxy.NO_PROXY);
            applyTrust(conn, pinned);
            conn.setConnectTimeout(15000);
            conn.setReadTimeout(60000);
            conn.setInstanceFollowRedirects(false);
            conn.setUseCaches(false);
            conn.setRequestMethod("GET");
            conn.setRequestProperty("Accept", "application/octet-stream, text/x-python, */*");
            conn.setRequestProperty("Accept-Encoding", "identity");
            conn.setRequestProperty("User-Agent", USER_AGENT);
            String webPath = "tanks".equals(game) ? "/tanks/" : ("microrts".equals(game) ? "/microrts/" : "/carbon/");
            conn.setRequestProperty("Referer", BASE + webPath);
            String cookie = prefs.getString("cookie", "");
            if (cookie.length() > 0) conn.setRequestProperty("Cookie", cookie);

            int status = conn.getResponseCode();
            captureSessionCookie(conn);
            if (status != 200) {
                String errBody = readLimitedText(conn.getErrorStream(), 8192);
                String serverMsg = parseSourceError(errBody);
                if (status == 401) {
                    return strategyDownloadError("login_required",
                            serverMsg.length() > 0 ? serverMsg : "登录状态已失效，请重新登录后再下载");
                }
                if (status == 403 || status == 404) {
                    return strategyDownloadError("forbidden", "当前账号无权下载该策略，可能已取消开源或不属于当前账号");
                }
                String suffix = serverMsg.length() > 0 ? "：" + serverMsg : "";
                return strategyDownloadError("http_error", "下载失败（HTTP " + status + "）" + suffix);
            }

            String disposition = conn.getHeaderField("Content-Disposition");
            String contentEncoding = conn.getHeaderField("Content-Encoding");
            String contentType = conn.getContentType();
            byte[] raw = readBytesLimited(conn.getInputStream(), STRATEGY_SOURCE_MAX_BYTES);
            if (raw == null) return strategyDownloadError("too_large", "策略源码超过大小限制，无法下载");
            if (disposition == null || !disposition.toLowerCase(Locale.US).startsWith("attachment")) {
                String text = new String(raw, StandardCharsets.UTF_8);
                String msg = parseSourceError(text);
                if (contentType != null && contentType.toLowerCase(Locale.US).contains("json")) {
                    return strategyDownloadError("forbidden", msg.length() > 0 ? msg : "当前账号无权下载该策略");
                }
                return strategyDownloadError("not_source", msg.length() > 0 ? msg : "该策略未公开或无权访问");
            }
            boolean gzip = (contentEncoding != null && contentEncoding.toLowerCase(Locale.US).contains("gzip"))
                    || (raw.length >= 2 && (raw[0] & 0xff) == 0x1f && (raw[1] & 0xff) == 0x8b);
            byte[] bytes = gzip ? gunzipLimited(raw, STRATEGY_SOURCE_MAX_BYTES) : raw;
            if (bytes == null) return strategyDownloadError("too_large", "策略源码超过大小限制，无法下载");
            if (bytes.length == 0) return strategyDownloadError("empty", "策略源码为空，无法下载");

            String filename = safeStrategyFilename(game, rawName);
            String savedPath;
            try {
                savedPath = saveStrategySource(filename, bytes);
            } catch (Exception e) {
                Log.w(TAG, "save strategy source failed: " + e, e);
                return strategyDownloadError("storage", "文件保存失败，请检查存储空间后重试");
            }
            String actualName = savedPath.substring(savedPath.lastIndexOf('/') + 1);
            JSONObject out = new JSONObject();
            out.put("ok", true);
            out.put("filename", actualName);
            out.put("path", savedPath);
            out.put("size", bytes.length);
            return out.toString();
        } finally {
            if (conn != null) conn.disconnect();
        }
    }

    private static String parseSourceError(String body) {
        if (body == null || body.length() == 0) return "";
        try {
            JSONObject o = new JSONObject(body);
            return o.optString("error", "");
        } catch (Exception e) {
            return "";
        }
    }

    private static byte[] readBytesLimited(InputStream in, long limit) throws Exception {
        if (in == null) return new byte[0];
        try {
            ByteArrayOutputStream bos = new ByteArrayOutputStream();
            byte[] buf = new byte[8192];
            long total = 0;
            int n;
            while ((n = in.read(buf)) > 0) {
                total += n;
                if (total > limit) return null;
                bos.write(buf, 0, n);
            }
            return bos.toByteArray();
        } finally {
            try { in.close(); } catch (Exception ignored) { }
        }
    }

    private static String readLimitedText(InputStream in, int limit) {
        if (in == null) return "";
        try {
            ByteArrayOutputStream bos = new ByteArrayOutputStream();
            byte[] buf = new byte[2048];
            int n;
            while ((n = in.read(buf)) > 0) {
                int remain = limit - bos.size();
                if (remain <= 0) break;
                bos.write(buf, 0, Math.min(n, remain));
                if (bos.size() >= limit) break;
            }
            return bos.toString("UTF-8");
        } catch (Exception e) {
            return "";
        } finally {
            try { in.close(); } catch (Exception ignored) { }
        }
    }

    private static byte[] gunzipLimited(byte[] raw, long limit) {
        GZIPInputStream gz = null;
        try {
            gz = new GZIPInputStream(new ByteArrayInputStream(raw));
            return readBytesLimited(gz, limit);
        } catch (Exception e) {
            return null;
        } finally {
            if (gz != null) try { gz.close(); } catch (Exception ignored) { }
        }
    }

    private static String safeStrategyFilename(String game, String rawName) {
        String name = rawName == null ? "" : rawName.trim();
        StringBuilder sb = new StringBuilder();
        for (int i = 0; i < name.length() && sb.length() < 80; i++) {
            char c = name.charAt(i);
            if (c < 0x20 || c == 0x7f || c == '/' || c == '\\' || c == ':' || c == '*' || c == '?'
                    || c == '"' || c == '<' || c == '>' || c == '|') {
                sb.append('_');
            } else {
                sb.append(c);
            }
        }
        String safe = sb.toString().trim();
        while (safe.startsWith(".")) safe = safe.substring(1).trim();
        while (safe.endsWith(".")) safe = safe.substring(0, safe.length() - 1).trim();
        if (safe.toLowerCase(Locale.US).endsWith(".py")) {
            safe = safe.substring(0, safe.length() - 3).trim();
        }
        if (safe.length() > 72) safe = safe.substring(0, 72).trim();
        if (safe.length() == 0) {
            safe = "carbon".equals(game) ? "submission" : ("tanks".equals(game) ? "tanks-agent" : "microrts-agent");
        }
        if (!"carbon".equals(game)) {
            safe = safe + "-" + ("tanks".equals(game) ? "tanks" : "microrts");
        }
        return safe + ".py";
    }

    private String saveStrategySource(String filename, byte[] bytes) throws Exception {
        if (Build.VERSION.SDK_INT >= 29) {
            return saveStrategySourceApi29(filename, bytes);
        }
        File base = getExternalFilesDir(Environment.DIRECTORY_DOWNLOADS);
        if (base == null) base = new File(getFilesDir(), "Download");
        File dir = new File(base, "CarbonBoard");
        if (!dir.exists() && !dir.mkdirs()) throw new Exception("mkdir failed");
        File file = new File(dir, filename);
        String stem = filename.toLowerCase(Locale.US).endsWith(".py")
                ? filename.substring(0, filename.length() - 3) : filename;
        int n = 1;
        while (file.exists()) {
            file = new File(dir, stem + " (" + n + ").py");
            n++;
        }
        FileOutputStream fos = null;
        try {
            fos = new FileOutputStream(file);
            fos.write(bytes);
            fos.flush();
        } finally {
            if (fos != null) try { fos.close(); } catch (Exception ignored) { }
        }
        return "Android/data/com.carbonleague.board/files/Download/CarbonBoard/" + file.getName();
    }

    private String saveStrategySourceApi29(String filename, byte[] bytes) throws Exception {
        ContentValues values = new ContentValues();
        values.put(MediaStore.Downloads.DISPLAY_NAME, filename);
        values.put(MediaStore.Downloads.MIME_TYPE, "text/x-python");
        values.put(MediaStore.Downloads.RELATIVE_PATH, Environment.DIRECTORY_DOWNLOADS + "/CarbonBoard");
        values.put(MediaStore.Downloads.IS_PENDING, 1);
        Uri uri = getContentResolver().insert(MediaStore.Downloads.EXTERNAL_CONTENT_URI, values);
        if (uri == null) throw new Exception("insert failed");
        boolean success = false;
        try {
            OutputStream os = getContentResolver().openOutputStream(uri);
            if (os == null) throw new Exception("open stream failed");
            try {
                os.write(bytes);
                os.flush();
            } finally {
                try { os.close(); } catch (Exception ignored) { }
            }
            ContentValues done = new ContentValues();
            done.put(MediaStore.Downloads.IS_PENDING, 0);
            getContentResolver().update(uri, done, null, null);
            success = true;
        } finally {
            if (!success) {
                try { getContentResolver().delete(uri, null, null); } catch (Exception ignored) { }
            }
        }
        String actual = filename;
        Cursor cursor = null;
        try {
            cursor = getContentResolver().query(uri,
                    new String[]{MediaStore.Downloads.DISPLAY_NAME}, null, null, null);
            if (cursor != null && cursor.moveToFirst()) {
                String got = cursor.getString(0);
                if (got != null && got.length() > 0) actual = got;
            }
        } catch (Exception ignored) {
        } finally {
            if (cursor != null) try { cursor.close(); } catch (Exception ignored) { }
        }
        return Environment.DIRECTORY_DOWNLOADS + "/CarbonBoard/" + actual;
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

    private List<X509Certificate> getOfficialCas() throws Exception {
        if (officialCas == null) {
            synchronized (this) {
                if (officialCas == null) {
                    InputStream primary = getResources().openRawResource(R.raw.official_ca);
                    InputStream extra = getResources().openRawResource(R.raw.official_ca_extra);
                    try {
                        officialCas = OfficialTls.loadPinnedAnchors(primary, extra);
                    } finally {
                        closeQuietly(primary);
                        closeQuietly(extra);
                    }
                }
            }
        }
        return officialCas;
    }

    private SSLSocketFactory getOfficialSocketFactory() throws Exception {
        if (officialSocketFactory == null) {
            synchronized (this) {
                if (officialSocketFactory == null) {
                    officialSocketFactory = OfficialTls.createSocketFactory(getOfficialCas());
                }
            }
        }
        return officialSocketFactory;
    }

    /**
     * 证书链已落到内置官网 CA 集合后再精确校验叶证书 SAN，仅允许：
     * - IP 117.72.210.134（带 SNI 时 ALB 下发）
     * - DNS default.domain（未带 SNI 时同一套证书签发的 ALB 默认证书）
     * 直接解析 SAN 而不依赖系统默认 HostnameVerifier，避免不同 Android 版本差异导致刷新失败。
     */
    private final class OfficialHostnameVerifier implements HostnameVerifier {
        @Override
        public boolean verify(String hostname, SSLSession session) {
            try {
                Certificate[] peer = session.getPeerCertificates();
                if (peer == null || peer.length == 0) {
                    OfficialTls.recordError("no peer certificates");
                    return false;
                }
                X509Certificate[] chain = new X509Certificate[peer.length];
                for (int i = 0; i < peer.length; i++) {
                    if (!(peer[i] instanceof X509Certificate)) {
                        OfficialTls.recordError("non-X509 peer certificate");
                        return false;
                    }
                    chain[i] = (X509Certificate) peer[i];
                }
                try {
                    OfficialTls.verifyChain(chain, getOfficialCas());
                } catch (Exception e) {
                    OfficialTls.recordError("chain: " + e.getMessage());
                    return false;
                }
                X509Certificate leaf = chain[0];
                if (!OfficialTls.verifyHostname(leaf)) {
                    String sans = "?";
                    try { sans = String.valueOf(leaf.getSubjectAlternativeNames()); } catch (Exception ignored) { }
                    OfficialTls.recordError("hostname: " + leaf.getSubjectX500Principal() + " sans=" + sans);
                    return false;
                }
                return true;
            } catch (Exception e) {
                OfficialTls.recordError("verify: " + e);
                return false;
            }
        }
    }

    private String fetchImage(String path) throws Exception {
        if (path == null || !AVATAR_PATH.matcher(path).matches()) return "";
        URL url = new URL(BASE + path);
        HttpURLConnection conn = (HttpURLConnection) url.openConnection(Proxy.NO_PROXY);
        applyTrust(conn);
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

    /* ---------------- 原生回放浮层 ---------------- */
    private int dp(int value) {
        return Math.round(value * getResources().getDisplayMetrics().density);
    }

    private static boolean isSafeMatchId(String id) {
        return id != null && id.matches("^[0-9a-fA-F]{8,96}$");
    }

    @SuppressLint("SetJavaScriptEnabled")
    private void buildReplayOverlay() {
        int bgColor = Color.parseColor("#0b0d11");
        FrameLayout overlay = new FrameLayout(this);
        overlay.setBackgroundColor(bgColor);
        overlay.setClickable(true);
        replayOverlay = overlay;

        WebView wv = new WebView(this);
        wv.setBackgroundColor(bgColor);
        wv.setOverScrollMode(View.OVER_SCROLL_NEVER);
        WebSettings s = wv.getSettings();
        s.setJavaScriptEnabled(true);
        s.setDomStorageEnabled(true);
        s.setAllowFileAccess(false);
        s.setAllowContentAccess(false);
        s.setSupportZoom(false);
        s.setBuiltInZoomControls(false);
        s.setDisplayZoomControls(false);
        s.setTextZoom(100);
        s.setCacheMode(WebSettings.LOAD_DEFAULT);
        s.setMediaPlaybackRequiresUserGesture(true);
        s.setUserAgentString(s.getUserAgentString() + " CarbonBoard/" + BuildConfig.VERSION_NAME);
        wv.setWebChromeClient(new WebChromeClient() {
            @Override
            public boolean onConsoleMessage(ConsoleMessage cm) {
                if (cm != null) Log.d(TAG, "[replay] " + cm.message() + " @" + cm.lineNumber());
                return true;
            }
        });
        wv.setWebViewClient(new WebViewClient() {
            @Override
            public boolean shouldOverrideUrlLoading(WebView view, WebResourceRequest request) {
                return handleReplayUri(request != null ? request.getUrl() : null);
            }

            @Override
            public boolean shouldOverrideUrlLoading(WebView view, String url) {
                return handleReplayUri(url != null ? Uri.parse(url) : null);
            }

            @Override
            public void onPageStarted(WebView view, String url, android.graphics.Bitmap favicon) {
                showReplayLoading("正在加载回放…");
            }

            @Override
            public void onPageFinished(WebView view, String url) {
                hideReplayLoading();
            }

            @Override
            public void onReceivedError(WebView view, WebResourceRequest request, WebResourceError error) {
                if (request != null && request.isForMainFrame()) {
                    showReplayError("回放加载失败，请检查网络后重试");
                }
            }

            @Override
            public void onReceivedHttpError(WebView view, WebResourceRequest request, WebResourceResponse errorResponse) {
                if (request != null && request.isForMainFrame() && errorResponse != null && errorResponse.getStatusCode() >= 400) {
                    showReplayError("回放暂时无法加载（HTTP " + errorResponse.getStatusCode() + "）");
                }
            }

            @Override
            public void onReceivedSslError(WebView view, SslErrorHandler handler, SslError error) {
                if (isOfficialSslError(error)) {
                    handler.proceed();
                } else {
                    handler.cancel();
                    showReplayError("回放页面证书校验失败");
                }
            }
        });
        replayWebView = wv;
        overlay.addView(wv, new FrameLayout.LayoutParams(
                FrameLayout.LayoutParams.MATCH_PARENT, FrameLayout.LayoutParams.MATCH_PARENT));

        TextView close = new TextView(this);
        close.setText("✕");
        close.setTextColor(Color.WHITE);
        close.setTextSize(TypedValue.COMPLEX_UNIT_SP, 17);
        close.setGravity(Gravity.CENTER);
        close.setContentDescription("关闭回放");
        GradientDrawable closeBg = new GradientDrawable();
        closeBg.setShape(GradientDrawable.OVAL);
        closeBg.setColor(Color.parseColor("#CC11151B"));
        closeBg.setStroke(dp(1), Color.parseColor("#55FFFFFF"));
        close.setBackground(closeBg);
        FrameLayout.LayoutParams closeLp = new FrameLayout.LayoutParams(dp(42), dp(42), Gravity.TOP | Gravity.END);
        closeLp.setMargins(0, dp(10), dp(12), 0);
        close.setElevation(dp(8));
        close.setOnClickListener(new View.OnClickListener() {
            @Override
            public void onClick(View v) { closeReplayOverlay(); }
        });
        overlay.addView(close, closeLp);

        TextView title = new TextView(this);
        title.setText("对局回放");
        title.setTextColor(Color.WHITE);
        title.setTextSize(TypedValue.COMPLEX_UNIT_SP, 12);
        title.setSingleLine(true);
        GradientDrawable titleBg = new GradientDrawable();
        titleBg.setCornerRadius(dp(14));
        titleBg.setColor(Color.parseColor("#CC11151B"));
        title.setBackground(titleBg);
        title.setPadding(dp(10), dp(6), dp(10), dp(6));
        FrameLayout.LayoutParams titleLp = new FrameLayout.LayoutParams(
                FrameLayout.LayoutParams.WRAP_CONTENT, FrameLayout.LayoutParams.WRAP_CONTENT, Gravity.TOP | Gravity.START);
        titleLp.setMargins(dp(12), dp(12), 0, 0);
        title.setElevation(dp(8));
        overlay.addView(title, titleLp);
        replayTitleView = title;

        TextView loading = new TextView(this);
        loading.setText("正在加载回放…");
        loading.setTextColor(Color.parseColor("#D7DCE5"));
        loading.setTextSize(TypedValue.COMPLEX_UNIT_SP, 13);
        loading.setGravity(Gravity.CENTER);
        loading.setPadding(dp(18), dp(16), dp(18), dp(16));
        GradientDrawable loadingBg = new GradientDrawable();
        loadingBg.setCornerRadius(dp(12));
        loadingBg.setColor(Color.parseColor("#E611151B"));
        loading.setBackground(loadingBg);
        loading.setElevation(dp(10));
        FrameLayout.LayoutParams loadingLp = new FrameLayout.LayoutParams(
                FrameLayout.LayoutParams.WRAP_CONTENT, FrameLayout.LayoutParams.WRAP_CONTENT, Gravity.CENTER);
        loading.setOnClickListener(new View.OnClickListener() {
            @Override
            public void onClick(View v) {
                if (replayHadError) retryLastReplay();
            }
        });
        overlay.addView(loading, loadingLp);
        replayLoadingView = loading;
        overlay.setVisibility(View.GONE);
    }

    private void openReplayOverlay(String game, String matchId, int gameNo, int step) {
        if (game == null || matchId == null) return;
        String g = game.trim().toLowerCase(Locale.ROOT);
        if (!"carbon".equals(g) && !"tanks".equals(g) && !"mr".equals(g)) return;
        String id = matchId.trim();
        if (!isSafeMatchId(id)) return;
        final int safeNo = Math.max(1, Math.min(gameNo, 99));
        final int safeStep = Math.max(0, Math.min(step, 10000000));
        lastReplayGame = g;
        lastReplayMatchId = id;
        lastReplayGameNo = safeNo;
        lastReplayStep = safeStep;

        if (replayOverlay == null) buildReplayOverlay();
        if (replayOverlay == null || replayWebView == null) return;
        replayRequestSeq++;
        final int seq = replayRequestSeq;
        if (replayTitleView != null) {
            replayTitleView.setText("carbon".equals(g) ? "捕碳回放" : ("tanks".equals(g) ? "坦克混战回放" : "microRTS 回放"));
        }
        showReplayLoading("正在加载回放…");
        if (replayOverlay.getParent() == null && rootView != null) {
            rootView.addView(replayOverlay, new FrameLayout.LayoutParams(
                    FrameLayout.LayoutParams.MATCH_PARENT, FrameLayout.LayoutParams.MATCH_PARENT));
        }
        replayOverlay.setVisibility(View.VISIBLE);
        replayOverlay.bringToFront();
        replayWebView.stopLoading();

        if ("carbon".equals(g)) {
            final String path = "/replay/" + id + "/" + safeNo
                    + "?classic=1&layout=studio-20261208" + (safeStep > 0 ? "&step=" + safeStep : "");
            io.execute(new Runnable() {
                @Override
                public void run() {
                    String html = null;
                    String err = null;
                    try {
                        html = fetchOfficialReplayHtml(path);
                    } catch (Exception e) {
                        err = describeError(e);
                        Log.w(TAG, "replay fetch failed", e);
                    }
                    final String htmlFinal = html;
                    final String errFinal = err;
                    main.post(new Runnable() {
                        @Override
                        public void run() {
                            if (seq != replayRequestSeq || replayWebView == null || replayOverlay == null
                                    || replayOverlay.getVisibility() != View.VISIBLE) return;
                            if (htmlFinal == null || htmlFinal.length() == 0) {
                                String detail = errFinal != null && errFinal.length() > 0 ? "：" + limit(errFinal, 120) : "，请稍后重试";
                                showReplayError("回放加载失败" + detail);
                                return;
                            }
                            try {
                                String replayUrl = BASE + path;
                                replayWebView.loadDataWithBaseURL(replayUrl, htmlFinal, "text/html", "utf-8", replayUrl);
                            } catch (Exception e) {
                                Log.w(TAG, "replay loadData failed", e);
                                showReplayError("回放页面加载失败");
                            }
                        }
                    });
                }
            });
        } else {
            String url;
            try {
                String cookie = prefs.getString("cookie", "");
                if (cookie != null && cookie.length() > 0) CookieManager.getInstance().setCookie(BASE, cookie);
            } catch (Exception e) {
                Log.w(TAG, "replay cookie sync failed", e);
            }
            if ("tanks".equals(g)) {
                url = BASE + "/tanks/?watch=" + Uri.encode(id) + (safeStep > 0 ? "&step=" + safeStep : "");
            } else {
                url = BASE + "/microrts/replay/" + Uri.encode(id) + (safeStep > 0 ? "?step=" + safeStep : "");
            }
            try {
                replayWebView.loadUrl(url);
            } catch (Exception e) {
                Log.w(TAG, "replay loadUrl failed", e);
                showReplayError("回放页面加载失败");
            }
        }
    }

    private void retryLastReplay() {
        if (lastReplayMatchId == null || lastReplayMatchId.length() == 0) return;
        openReplayOverlay(lastReplayGame, lastReplayMatchId, lastReplayGameNo, lastReplayStep);
    }

    private void closeReplayOverlay() {
        replayRequestSeq++;
        replayHadError = false;
        if (replayOverlay != null) replayOverlay.setVisibility(View.GONE);
        if (replayWebView != null) {
            replayWebView.stopLoading();
            replayWebView.loadUrl("about:blank");
        }
    }

    private void showReplayLoading(String message) {
        replayHadError = false;
        if (replayLoadingView != null) {
            replayLoadingView.setText(message == null ? "正在加载回放…" : message);
            replayLoadingView.setVisibility(View.VISIBLE);
        }
    }

    private void showReplayError(String message) {
        replayHadError = true;
        if (replayLoadingView != null) {
            replayLoadingView.setText((message == null ? "回放加载失败" : message) + "\n点击重试");
            replayLoadingView.setVisibility(View.VISIBLE);
        }
    }

    private void hideReplayLoading() {
        if (!replayHadError && replayLoadingView != null) replayLoadingView.setVisibility(View.GONE);
    }

    private boolean handleReplayUri(Uri uri) {
        if (uri == null) return false;
        String scheme = uri.getScheme();
        String host = uri.getHost();
        if (("https".equalsIgnoreCase(scheme) || "http".equalsIgnoreCase(scheme))
                && "117.72.210.134".equals(host)) {
            return false;
        }
        if ("http".equalsIgnoreCase(scheme) || "https".equalsIgnoreCase(scheme)) {
            try {
                Intent i = new Intent(Intent.ACTION_VIEW, uri);
                i.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK);
                startActivity(i);
            } catch (Exception e) {
                Log.w(TAG, "replay external link failed", e);
            }
        }
        return true;
    }

    private boolean isOfficialSslError(SslError error) {
        if (error == null) return false;
        String url = error.getUrl();
        if (url == null || !(url.equals(BASE) || url.startsWith(BASE + "/"))) return false;
        SslCertificate cert = error.getCertificate();
        X509Certificate leaf = sslCertToX509(cert);
        if (leaf == null) return false;
        try {
            if (!OfficialTls.verifyHostname(leaf)) return false;
            OfficialTls.verifyChain(new X509Certificate[]{leaf}, getOfficialCas());
            return true;
        } catch (Exception e) {
            Log.w(TAG, "replay ssl rejected: " + describeError(e));
            return false;
        }
    }

    private static X509Certificate sslCertToX509(SslCertificate cert) {
        if (cert == null) return null;
        try {
            Bundle state = SslCertificate.saveState(cert);
            byte[] bytes = state == null ? null : state.getByteArray("x509-certificate");
            if (bytes == null) return null;
            CertificateFactory cf = CertificateFactory.getInstance("X.509");
            Certificate parsed = cf.generateCertificate(new ByteArrayInputStream(bytes));
            return parsed instanceof X509Certificate ? (X509Certificate) parsed : null;
        } catch (Exception e) {
            return null;
        }
    }

    private String fetchOfficialReplayHtml(String path) throws Exception {
        URL url = new URL(BASE + path);
        try {
            return httpGetOfficialRaw(url, true);
        } catch (Exception pinnedError) {
            if (!isTlsFailure(pinnedError)) throw pinnedError;
            try {
                return httpGetOfficialRaw(url, false);
            } catch (Exception platformError) {
                throw new Exception("pinned[" + describeError(pinnedError) + "] platform[" + describeError(platformError) + "]");
            }
        }
    }

    private String httpGetOfficialRaw(URL url, boolean pinned) throws Exception {
        HttpURLConnection conn = (HttpURLConnection) url.openConnection(Proxy.NO_PROXY);
        applyTrust(conn, pinned);
        conn.setConnectTimeout(12000);
        conn.setReadTimeout(25000);
        conn.setInstanceFollowRedirects(false);
        conn.setUseCaches(false);
        conn.setRequestMethod("GET");
        conn.setRequestProperty("Accept", "text/html,application/xhtml+xml,*/*");
        conn.setRequestProperty("Accept-Encoding", "identity");
        conn.setRequestProperty("User-Agent", USER_AGENT);
        try {
            int status = conn.getResponseCode();
            if (status < 200 || status >= 300) throw new Exception("HTTP " + status);
            InputStream in = conn.getInputStream();
            return readHtmlMaybeGzip(in);
        } finally {
            conn.disconnect();
        }
    }

    /** 官网回放页可能忽略 Accept-Encoding: identity 仍返回 gzip，按魔数自动解压为 UTF-8 HTML。 */
    private static String readHtmlMaybeGzip(InputStream in) throws Exception {
        if (in == null) return "";
        try {
            ByteArrayOutputStream bos = new ByteArrayOutputStream();
            byte[] buf = new byte[8192];
            int n;
            while ((n = in.read(buf)) > 0) bos.write(buf, 0, n);
            byte[] raw = bos.toByteArray();
            if (raw.length >= 2 && (raw[0] & 0xFF) == 0x1f && (raw[1] & 0xFF) == 0x8b) {
                GZIPInputStream gz = new GZIPInputStream(new ByteArrayInputStream(raw));
                try {
                    ByteArrayOutputStream out = new ByteArrayOutputStream();
                    while ((n = gz.read(buf)) > 0) out.write(buf, 0, n);
                    return new String(out.toByteArray(), StandardCharsets.UTF_8);
                } finally {
                    try { gz.close(); } catch (Exception ignored) { }
                }
            }
            return new String(raw, StandardCharsets.UTF_8);
        } finally {
            try { in.close(); } catch (Exception ignored) { }
        }
    }

    private String httpCall(String method, String path, String body, String csrf) throws Exception {
        if (path == null || !path.startsWith("/api/")) {
            return errorWrapper("不支持的请求路径");
        }
        URL url = new URL(BASE + path);
        try {
            return httpCallOnce(url, method, body, csrf, true);
        } catch (Exception pinnedError) {
            if (!isTlsFailure(pinnedError)) throw pinnedError;
            OfficialTls.takeLastError();
            try {
                // 回退到系统默认 SSLSocketFactory（Network Security Config 对官网只信任 @raw/official_ca），
                // HostnameVerifier 仍会再次校验内置 CA 证书链和 SAN，不会放宽信任范围。
                return httpCallOnce(url, method, body, csrf, false);
            } catch (Exception platformError) {
                Exception combined = new Exception(
                        "pinned[" + describeError(pinnedError) + "] platform[" + describeError(platformError) + "]");
                throw combined;
            }
        }
    }

    private String httpCallOnce(URL url, String method, String body, String csrf, boolean pinned) throws Exception {
        HttpURLConnection conn = (HttpURLConnection) url.openConnection(Proxy.NO_PROXY);
        applyTrust(conn, pinned);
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

        try {
            int status = conn.getResponseCode();
            captureSessionCookie(conn);

            InputStream in = (status >= 200 && status < 400) ? conn.getInputStream() : conn.getErrorStream();
            String text = readAll(in);

            JSONObject outer = new JSONObject();
            outer.put("status", status);
            outer.put("body", text == null ? "" : text);
            return outer.toString();
        } finally {
            conn.disconnect();
        }
    }

    private static boolean isTlsFailure(Throwable error) {
        for (Throwable t = error; t != null; t = t.getCause()) {
            if (t instanceof javax.net.ssl.SSLException
                    || t instanceof java.security.cert.CertificateException
                    || t instanceof java.security.GeneralSecurityException
                    || t instanceof RuntimeException) {
                return true;
            }
        }
        return false;
    }

    private static String describeError(Throwable error) {
        StringBuilder sb = new StringBuilder();
        String lastMsg = "";
        int depth = 0;
        for (Throwable t = error; t != null && depth < 4; t = t.getCause(), depth++) {
            String cls = t.getClass().getSimpleName();
            String msg = t.getMessage();
            msg = msg == null ? "" : msg.replace('\n', ' ').replace('\r', ' ');
            if (msg.length() > 0 && msg.equals(lastMsg)) continue;
            if (sb.length() > 0) sb.append(" <- ");
            sb.append(cls);
            if (msg.length() > 0) {
                sb.append(": ").append(msg);
                lastMsg = msg;
            }
        }
        return sb.toString();
    }

    private static String limit(String text, int max) {
        if (text == null) return "";
        return text.length() <= max ? text : text.substring(0, max - 1) + "…";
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