package com.kyphara.beauty;

import android.content.ActivityNotFoundException;
import android.content.Intent;
import android.graphics.Color;
import android.net.Uri;
import android.os.Bundle;
import android.os.Handler;
import android.os.Looper;
import android.speech.tts.TextToSpeech;
import android.speech.tts.UtteranceProgressListener;
import android.view.View;
import android.view.ViewTreeObserver;
import android.webkit.JavascriptInterface;
import android.webkit.WebResourceRequest;
import android.webkit.WebSettings;
import android.webkit.WebView;
import android.webkit.WebViewClient;
import android.widget.FrameLayout;

import androidx.activity.OnBackPressedCallback;
import androidx.appcompat.app.AppCompatActivity;
import androidx.browser.customtabs.CustomTabColorSchemeParams;
import androidx.browser.customtabs.CustomTabsIntent;
import androidx.core.graphics.Insets;
import androidx.core.view.ViewCompat;
import androidx.core.view.WindowInsetsCompat;

import java.util.ArrayList;
import java.util.List;
import java.util.Locale;

public class MainActivity extends AppCompatActivity {
    private static final String HOME = "https://truxz78-png.github.io/kyphara-app/";
    private static final String HOST = "truxz78-png.github.io";
    private static final String PATH = "/kyphara-app";
    private static final int PINK = Color.parseColor("#E8175D");
    private static final int BG = Color.parseColor("#FFF4F7");
    private WebView web;
    private volatile boolean ready = false;
    private TextToSpeech tts;
    private volatile boolean ttsOk = false;

    @Override
    protected void onCreate(Bundle savedInstanceState) {
        super.onCreate(savedInstanceState);
        FrameLayout root = new FrameLayout(this);
        root.setBackgroundColor(BG);
        web = new WebView(this);
        web.setBackgroundColor(BG);
        root.addView(web);
        setContentView(root);

        // Keep the pink splash screen until the page is translated and drawn
        // (no white page and no spinner). Safety limit: 4 seconds.
        final View content = findViewById(android.R.id.content);
        content.getViewTreeObserver().addOnPreDrawListener(new ViewTreeObserver.OnPreDrawListener() {
            @Override
            public boolean onPreDraw() {
                if (ready) {
                    content.getViewTreeObserver().removeOnPreDrawListener(this);
                    return true;
                }
                return false;
            }
        });
        new Handler(Looper.getMainLooper()).postDelayed(this::markReady, 4000);

        // Android 15+ draws edge to edge: keep content clear of the system bars
        ViewCompat.setOnApplyWindowInsetsListener(root, (v, insets) -> {
            Insets bars = insets.getInsets(WindowInsetsCompat.Type.systemBars());
            v.setPadding(bars.left, bars.top, bars.right, bars.bottom);
            return WindowInsetsCompat.CONSUMED;
        });

        WebSettings s = web.getSettings();
        s.setJavaScriptEnabled(true);
        s.setDomStorageEnabled(true);
        s.setCacheMode(WebSettings.LOAD_DEFAULT);

        web.addJavascriptInterface(new Object() {
            @JavascriptInterface
            public void ready() {
                runOnUiThread(MainActivity.this::markReady);
            }
        }, "KyApp");

        // Read-aloud for Ask Kyphara: the WebView has no voice of its own, so the page
        // uses the phone's text-to-speech through this bridge (window.KyTTS).
        tts = new TextToSpeech(this, status -> ttsOk = status == TextToSpeech.SUCCESS);
        tts.setOnUtteranceProgressListener(new UtteranceProgressListener() {
            @Override public void onStart(String id) { }
            @Override public void onDone(String id) { if (id.endsWith("#last")) done(); }
            @Override public void onError(String id) { done(); }
        });
        web.addJavascriptInterface(new Object() {
            @JavascriptInterface
            public boolean available() { return ttsOk; }

            @JavascriptInterface
            public void speak(String text, String lang, float rate) {
                if (!ttsOk || text == null) return;
                tts.stop();
                Locale loc = Locale.forLanguageTag(lang == null || lang.isEmpty() ? "en" : lang);
                if (tts.isLanguageAvailable(loc) >= TextToSpeech.LANG_AVAILABLE) tts.setLanguage(loc);
                tts.setSpeechRate(Math.max(0.5f, Math.min(2f, rate)));
                List<String> parts = split(text, 3000);
                for (int i = 0; i < parts.size(); i++) {
                    String id = "ky" + i + (i == parts.size() - 1 ? "#last" : "");
                    tts.speak(parts.get(i), TextToSpeech.QUEUE_ADD, null, id);
                }
            }

            @JavascriptInterface
            public void stop() { if (tts != null) tts.stop(); }
        }, "KyTTS");

        web.setWebViewClient(new WebViewClient() {
            @Override
            public boolean shouldOverrideUrlLoading(WebView view, WebResourceRequest request) {
                return handle(request.getUrl());
            }
        });

        getOnBackPressedDispatcher().addCallback(this, new OnBackPressedCallback(true) {
            @Override
            public void handleOnBackPressed() {
                if (web.canGoBack()) {
                    web.goBack();
                } else {
                    setEnabled(false);
                    getOnBackPressedDispatcher().onBackPressed();
                }
            }
        });

        if (savedInstanceState != null) {
            ready = true;
            web.restoreState(savedInstanceState);
        } else {
            web.loadUrl(HOME);
        }
    }

    private void done() {
        runOnUiThread(() -> web.evaluateJavascript("window.KyAsk&&KyAsk.ttsDone&&KyAsk.ttsDone()", null));
    }

    // Text-to-speech accepts about 4000 characters at a time: cut at sentence ends.
    private static List<String> split(String text, int max) {
        List<String> out = new ArrayList<>();
        StringBuilder cur = new StringBuilder();
        for (String sentence : text.split("(?<=[.!?。！？])\\s+")) {
            if (cur.length() + sentence.length() + 1 > max && cur.length() > 0) {
                out.add(cur.toString());
                cur.setLength(0);
            }
            if (sentence.length() > max) sentence = sentence.substring(0, max);
            if (cur.length() > 0) cur.append(' ');
            cur.append(sentence);
        }
        if (cur.length() > 0) out.add(cur.toString());
        return out;
    }

    @Override
    protected void onPause() {
        super.onPause();
        if (tts != null) tts.stop();
    }

    @Override
    protected void onDestroy() {
        if (tts != null) tts.shutdown();
        super.onDestroy();
    }

    private void markReady() {
        if (ready) return;
        ready = true;
        View content = findViewById(android.R.id.content);
        if (content != null) content.invalidate();
    }

    // Own pages stay inside the app. Stores open in a Chrome Custom Tab:
    // the phone's Back button closes the store and returns to Kyphara.
    private boolean handle(Uri uri) {
        String scheme = uri.getScheme() == null ? "" : uri.getScheme();
        if (("https".equals(scheme) || "http".equals(scheme))
                && HOST.equals(uri.getHost())
                && uri.getPath() != null && uri.getPath().startsWith(PATH)) {
            return false;
        }
        try {
            if ("mailto".equals(scheme)) {
                startActivity(new Intent(Intent.ACTION_SENDTO, uri));
            } else if ("intent".equals(scheme)) {
                Intent i = Intent.parseUri(uri.toString(), Intent.URI_INTENT_SCHEME);
                try {
                    startActivity(i);
                } catch (ActivityNotFoundException e) {
                    String fb = i.getStringExtra("browser_fallback_url");
                    if (fb != null) openTab(Uri.parse(fb));
                }
            } else if ("https".equals(scheme) || "http".equals(scheme)) {
                openTab(uri);
            } else {
                startActivity(new Intent(Intent.ACTION_VIEW, uri));
            }
        } catch (Exception ignored) {
        }
        return true;
    }

    private void openTab(Uri uri) {
        try {
            CustomTabsIntent tab = new CustomTabsIntent.Builder()
                    .setDefaultColorSchemeParams(new CustomTabColorSchemeParams.Builder()
                            .setToolbarColor(PINK).build())
                    .setShowTitle(true)
                    .build();
            tab.launchUrl(this, uri);
        } catch (Exception e) {
            startActivity(new Intent(Intent.ACTION_VIEW, uri));
        }
    }

    @Override
    protected void onSaveInstanceState(Bundle outState) {
        super.onSaveInstanceState(outState);
        web.saveState(outState);
    }
}
