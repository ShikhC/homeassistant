package com.farm.control;

import android.annotation.SuppressLint;
import android.content.SharedPreferences;
import android.graphics.Color;
import android.os.Bundle;
import android.os.Handler;
import android.os.Looper;
import android.view.View;
import android.webkit.CookieManager;
import android.webkit.JsPromptResult;
import android.webkit.JsResult;
import android.webkit.WebChromeClient;
import android.webkit.WebResourceError;
import android.webkit.WebResourceRequest;
import android.webkit.WebSettings;
import android.webkit.WebView;
import android.webkit.WebViewClient;
import android.widget.Button;
import android.widget.EditText;
import android.widget.LinearLayout;
import android.widget.ProgressBar;
import android.widget.TextView;

import androidx.activity.OnBackPressedCallback;
import androidx.appcompat.app.AlertDialog;
import androidx.appcompat.app.AppCompatActivity;
import androidx.core.graphics.Insets;
import androidx.core.view.ViewCompat;
import androidx.core.view.WindowInsetsCompat;

import java.io.BufferedReader;
import java.io.InputStreamReader;
import java.net.HttpURLConnection;
import java.net.URL;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

/**
 * Farm Control Android App:
 * Automatically probes Local Farm Wi-Fi first (fast 1.5s timeout), then fails over
 * seamlessly to the Tailscale URL over 4G/5G/remote Wi-Fi.
 * Both URLs are editable at runtime from the "Servers" button without rebuilding the APK.
 */
public class MainActivity extends AppCompatActivity {

    private static final String PREFS = "farm_control_prefs";
    private static final String KEY_LOCAL_URL = "local_url";
    private static final String KEY_REMOTE_URL = "remote_url";

    // Default URLs (user can change anytime in the Servers dialog)
    private static final String DEFAULT_LOCAL_URL = "http://192.168.68.82:8099";
    private static final String DEFAULT_REMOTE_URL = "http://100.73.41.80:8099";

    private WebView webView;
    private View overlayBox;
    private ProgressBar progressSpinner;
    private TextView tvOverlayTitle;
    private TextView tvOverlayDetail;
    private View offlineActions;
    private TextView tvConnBadge;

    private final ExecutorService executor = Executors.newSingleThreadExecutor();
    private final Handler mainHandler = new Handler(Looper.getMainLooper());
    private String activeBaseUrl = null;
    private boolean activeIsLocal = false;

    @SuppressLint("SetJavaScriptEnabled")
    @Override
    protected void onCreate(Bundle savedInstanceState) {
        super.onCreate(savedInstanceState);
        setContentView(R.layout.activity_main);

        View rootLayout = findViewById(R.id.root_layout);
        ViewCompat.setOnApplyWindowInsetsListener(rootLayout, (v, windowInsets) -> {
            Insets bars = windowInsets.getInsets(WindowInsetsCompat.Type.systemBars());
            v.setPadding(bars.left, bars.top, bars.right, bars.bottom);
            return WindowInsetsCompat.CONSUMED;
        });

        webView = findViewById(R.id.webview);
        overlayBox = findViewById(R.id.overlay_box);
        progressSpinner = findViewById(R.id.progress_spinner);
        tvOverlayTitle = findViewById(R.id.tv_overlay_title);
        tvOverlayDetail = findViewById(R.id.tv_overlay_detail);
        offlineActions = findViewById(R.id.offline_actions);
        tvConnBadge = findViewById(R.id.tv_conn_badge);

        Button btnReconnect = findViewById(R.id.btn_reconnect);
        Button btnServers = findViewById(R.id.btn_servers);
        Button btnOverlayRetry = findViewById(R.id.btn_overlay_retry);
        Button btnOverlayServers = findViewById(R.id.btn_overlay_servers);

        btnReconnect.setOnClickListener(v -> discoverAndLoad());
        btnOverlayRetry.setOnClickListener(v -> discoverAndLoad());
        btnServers.setOnClickListener(v -> showServersDialog());
        btnOverlayServers.setOnClickListener(v -> showServersDialog());

        setupWebView();

        getOnBackPressedDispatcher().addCallback(this, new OnBackPressedCallback(true) {
            @Override
            public void handleOnBackPressed() {
                if (webView.canGoBack()) {
                    webView.goBack();
                } else {
                    finish();
                }
            }
        });

        discoverAndLoad();
    }

    @SuppressLint("SetJavaScriptEnabled")
    private void setupWebView() {
        WebSettings ws = webView.getSettings();
        ws.setJavaScriptEnabled(true);
        ws.setDomStorageEnabled(true);
        ws.setDatabaseEnabled(true);
        ws.setCacheMode(WebSettings.LOAD_DEFAULT);
        ws.setLoadWithOverviewMode(true);
        ws.setUseWideViewPort(true);
        ws.setBuiltInZoomControls(false);

        CookieManager cm = CookieManager.getInstance();
        cm.setAcceptCookie(true);
        cm.setAcceptThirdPartyCookies(webView, true);

        webView.setWebViewClient(new WebViewClient() {
            @Override
            public void onPageFinished(WebView view, String url) {
                super.onPageFinished(view, url);
                CookieManager.getInstance().flush();
                overlayBox.setVisibility(View.GONE);
            }

            @Override
            public void onReceivedError(WebView view, WebResourceRequest request, WebResourceError error) {
                super.onReceivedError(view, request, error);
                if (request != null && request.isForMainFrame()) {
                    // Main page failed mid-session — automatically try failing over
                    if (activeIsLocal) {
                        discoverAndLoad();
                    } else {
                        showOffline("Lost connection to " + (activeBaseUrl != null ? activeBaseUrl : "server"));
                    }
                }
            }
        });

        webView.setWebChromeClient(new WebChromeClient() {
            @Override
            public boolean onJsConfirm(WebView view, String url, String message, JsResult result) {
                new AlertDialog.Builder(MainActivity.this)
                        .setTitle("Confirm")
                        .setMessage(message)
                        .setPositiveButton("OK", (d, w) -> result.confirm())
                        .setNegativeButton("Cancel", (d, w) -> result.cancel())
                        .setOnCancelListener(d -> result.cancel())
                        .show();
                return true;
            }

            @Override
            public boolean onJsPrompt(WebView view, String url, String message, String defaultValue, JsPromptResult result) {
                final EditText input = new EditText(MainActivity.this);
                input.setText(defaultValue != null ? defaultValue : "");
                new AlertDialog.Builder(MainActivity.this)
                        .setTitle("Input")
                        .setMessage(message)
                        .setView(input)
                        .setPositiveButton("OK", (d, w) -> result.confirm(input.getText().toString()))
                        .setNegativeButton("Cancel", (d, w) -> result.cancel())
                        .setOnCancelListener(d -> result.cancel())
                        .show();
                return true;
            }
        });
    }

    private String getLocalUrl() {
        SharedPreferences sp = getSharedPreferences(PREFS, MODE_PRIVATE);
        return normalizeUrl(sp.getString(KEY_LOCAL_URL, DEFAULT_LOCAL_URL));
    }

    private String getRemoteUrl() {
        SharedPreferences sp = getSharedPreferences(PREFS, MODE_PRIVATE);
        return normalizeUrl(sp.getString(KEY_REMOTE_URL, DEFAULT_REMOTE_URL));
    }

    private String normalizeUrl(String raw) {
        if (raw == null) return "";
        String s = raw.trim();
        while (s.endsWith("/")) {
            s = s.substring(0, s.length() - 1);
        }
        return s;
    }

    private void discoverAndLoad() {
        final String localUrl = getLocalUrl();
        final String remoteUrl = getRemoteUrl();

        overlayBox.setVisibility(View.VISIBLE);
        progressSpinner.setVisibility(View.VISIBLE);
        offlineActions.setVisibility(View.GONE);
        tvOverlayTitle.setText("Connecting to Farm...");
        tvOverlayDetail.setText("Checking Local Wi-Fi (" + localUrl + ") first...");
        tvConnBadge.setText("● Checking Local Wi-Fi...");
        tvConnBadge.setTextColor(Color.parseColor("#93A7C7"));

        executor.execute(() -> {
            // 1. Try Local Farm Wi-Fi first (fast 1.5s timeout so offline farm internet works instantly)
            if (!localUrl.isEmpty() && isHealthy(localUrl, 1500)) {
                mainHandler.post(() -> loadTarget(localUrl, true));
                return;
            }

            // 2. Fallback to Tailscale / Internet URL (3.5s timeout)
            mainHandler.post(() -> {
                tvOverlayDetail.setText("Local Wi-Fi unreachable.\nTrying Tailscale (" + remoteUrl + ")...");
                tvConnBadge.setText("● Trying Tailscale...");
            });

            if (!remoteUrl.isEmpty() && isHealthy(remoteUrl, 3500)) {
                mainHandler.post(() -> loadTarget(remoteUrl, false));
                return;
            }

            // 3. Both unreachable
            mainHandler.post(() -> showOffline(
                    "Could not reach Farm Control on either:\n"
                            + "• Local Wi-Fi: " + (localUrl.isEmpty() ? "(not set)" : localUrl) + "\n"
                            + "• Tailscale: " + (remoteUrl.isEmpty() ? "(not set)" : remoteUrl) + "\n\n"
                            + "Check that you are on Farm Wi-Fi OR that Tailscale VPN is switched ON."
            ));
        });
    }

    private boolean isHealthy(String baseUrl, int timeoutMs) {
        HttpURLConnection conn = null;
        try {
            URL url = new URL(baseUrl + "/api/health");
            conn = (HttpURLConnection) url.openConnection();
            conn.setRequestMethod("GET");
            conn.setConnectTimeout(timeoutMs);
            conn.setReadTimeout(timeoutMs);
            conn.setInstanceFollowRedirects(true);
            int code = conn.getResponseCode();
            if (code == 200) {
                try (BufferedReader br = new BufferedReader(new InputStreamReader(conn.getInputStream()))) {
                    String line = br.readLine();
                    return line != null && line.contains("farm_control");
                }
            }
            // Fallback for older server builds without /api/health: accept HTTP 200 on "/"
            conn.disconnect();
            URL rootUrl = new URL(baseUrl + "/");
            conn = (HttpURLConnection) rootUrl.openConnection();
            conn.setRequestMethod("GET");
            conn.setConnectTimeout(timeoutMs);
            conn.setReadTimeout(timeoutMs);
            return conn.getResponseCode() == 200;
        } catch (Exception ignored) {
            return false;
        } finally {
            if (conn != null) conn.disconnect();
        }
    }

    private void loadTarget(String baseUrl, boolean isLocal) {
        activeBaseUrl = baseUrl;
        activeIsLocal = isLocal;
        if (isLocal) {
            tvConnBadge.setText("● LOCAL Wi-Fi  (" + baseUrl.replace("http://", "") + ")");
            tvConnBadge.setTextColor(Color.parseColor("#34D399"));
        } else {
            tvConnBadge.setText("● TAILSCALE  (" + baseUrl.replace("https://", "").replace("http://", "") + ")");
            tvConnBadge.setTextColor(Color.parseColor("#38BDF8"));
        }
        webView.loadUrl(baseUrl + "/");
    }

    private void showOffline(String message) {
        overlayBox.setVisibility(View.VISIBLE);
        progressSpinner.setVisibility(View.GONE);
        offlineActions.setVisibility(View.VISIBLE);
        tvOverlayTitle.setText("Farm Server Unreachable");
        tvOverlayDetail.setText(message);
        tvConnBadge.setText("● OFFLINE");
        tvConnBadge.setTextColor(Color.parseColor("#F87171"));
    }

    private void showServersDialog() {
        LinearLayout layout = new LinearLayout(this);
        layout.setOrientation(LinearLayout.VERTICAL);
        int pad = (int) (18 * getResources().getDisplayMetrics().density);
        layout.setPadding(pad, pad, pad, pad / 2);

        TextView lblLocal = new TextView(this);
        lblLocal.setText("Local Farm Wi-Fi URL (tried first):");
        final EditText etLocal = new EditText(this);
        etLocal.setText(getLocalUrl());
        etLocal.setHint("http://192.168.68.82:8099");
        etLocal.setSingleLine(true);

        TextView lblRemote = new TextView(this);
        lblRemote.setText("\nTailscale / Internet URL (auto-fallback):");
        final EditText etRemote = new EditText(this);
        etRemote.setText(getRemoteUrl());
        etRemote.setHint("http://homeassistant.tail0b5409.ts.net:8099");
        etRemote.setSingleLine(true);

        layout.addView(lblLocal);
        layout.addView(etLocal);
        layout.addView(lblRemote);
        layout.addView(etRemote);

        new AlertDialog.Builder(this)
                .setTitle("Farm Server Addresses")
                .setView(layout)
                .setPositiveButton("Save & Connect", (d, w) -> {
                    getSharedPreferences(PREFS, MODE_PRIVATE)
                            .edit()
                            .putString(KEY_LOCAL_URL, normalizeUrl(etLocal.getText().toString()))
                            .putString(KEY_REMOTE_URL, normalizeUrl(etRemote.getText().toString()))
                            .apply();
                    discoverAndLoad();
                })
                .setNegativeButton("Cancel", null)
                .show();
    }

    @Override
    protected void onPause() {
        super.onPause();
        CookieManager.getInstance().flush();
    }

    @Override
    protected void onDestroy() {
        super.onDestroy();
        executor.shutdownNow();
    }
}
