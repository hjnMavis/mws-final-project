package com.example.photoviewer;

import android.content.Context;
import android.content.SharedPreferences;

/**
 * 서버 주소, 인증 방식, 토큰, REST API 경로를 한 곳에서 관리한다.
 * 값은 SharedPreferences 에 저장되고 설정 화면(SettingsActivity)에서 바꿀 수 있다.
 * 기본값은 BuildConfig (local.properties) 에서 온다. 토큰은 저장소 코드에 넣지 않는다.
 */
public class ApiConfig {
    public static final String LOCAL_URL = "http://10.0.2.2:8000";
    public static final String CLOUD_URL = "https://jun92.pythonanywhere.com";

    // 강의 자료 ch05 의 목록 API (설정 화면의 "ch05 목록 API" 버튼)
    public static final String CH05_LIST_PATH = "/api_root/Post/";
    public static final String DEFAULT_CREATE_PATH = "/api_root/Post/";
    public static final String DEFAULT_TOKEN_PATH = "/api-token-auth/";
    // FinalTerm 신규 이미지 목록·획득 API (페이지네이션·필터, 인증 필요) - 기본값
    public static final String NEW_LIST_PATH = "/api/images/";
    public static final String DEFAULT_LIST_PATH = CH05_LIST_PATH;

    private static final String PREFS = "photoblog_config";
    private static final String K_BASE_URL = "base_url";
    private static final String K_TOKEN = "token";
    private static final String K_SCHEME = "auth_scheme";
    private static final String K_LIST_PATH = "list_path";
    private static final String K_CREATE_PATH = "create_path";
    private static final String K_TOKEN_PATH = "token_path";
    private static final String K_USERNAME = "username";
    private static final String K_LAST_SEEN = "last_seen_id";

    private final SharedPreferences prefs;

    public ApiConfig(Context context) {
        prefs = context.getApplicationContext().getSharedPreferences(PREFS, Context.MODE_PRIVATE);
    }

    public String getBaseUrl() {
        String url = prefs.getString(K_BASE_URL, BuildConfig.DEFAULT_BASE_URL);
        return trimSlash(url == null || url.isEmpty() ? LOCAL_URL : url);
    }

    public String getToken() {
        return prefs.getString(K_TOKEN, BuildConfig.DEFAULT_TOKEN);
    }

    /** "JWT" (현재 서버, ch08) 또는 "Token" (ch05 강의 코드) */
    public String getAuthScheme() {
        return prefs.getString(K_SCHEME, BuildConfig.DEFAULT_AUTH_SCHEME);
    }

    public String getListPath() { return prefs.getString(K_LIST_PATH, DEFAULT_LIST_PATH); }
    public String getCreatePath() { return prefs.getString(K_CREATE_PATH, DEFAULT_CREATE_PATH); }
    public String getTokenPath() { return prefs.getString(K_TOKEN_PATH, DEFAULT_TOKEN_PATH); }
    public String getUsername() { return prefs.getString(K_USERNAME, ""); }

    /** 새 게시물 표시(NEW)를 위한 마지막으로 확인한 게시물 id. 서버별로 따로 저장한다 */
    public int getLastSeenId() { return prefs.getInt(K_LAST_SEEN + "@" + getBaseUrl(), -1); }
    public void setLastSeenId(int id) { prefs.edit().putInt(K_LAST_SEEN + "@" + getBaseUrl(), id).apply(); }

    public String listUrl() { return getBaseUrl() + ensureSlash(getListPath()); }
    /** 목록 API 가 신규 이미지 API(/api/images/ 형식, 필터·통계 지원)인지 */
    public boolean isNewApi() { return getListPath().contains("/api/images"); }

    /** F2 통계 API: {목록 경로}stats/ -> /api/images/stats/ */
    public String statsUrl() {
        String list = listUrl();
        return list + (list.endsWith("/") ? "" : "/") + "stats/";
    }

    public String createUrl() { return getBaseUrl() + ensureSlash(getCreatePath()); }
    public String tokenUrl() { return getBaseUrl() + ensureSlash(getTokenPath()); }

    public boolean hasToken() {
        String t = getToken();
        return t != null && !t.trim().isEmpty();
    }

    /** Authorization 헤더 값. 토큰이 없으면 null */
    public String authHeader() {
        if (!hasToken()) return null;
        return getAuthScheme() + " " + getToken().trim();
    }

    public void save(String baseUrl, String scheme, String token,
                     String listPath, String createPath, String tokenPath) {
        prefs.edit()
                .putString(K_BASE_URL, trimSlash(baseUrl.trim()))
                .putString(K_SCHEME, scheme)
                .putString(K_TOKEN, token.trim())
                .putString(K_LIST_PATH, listPath.trim())
                .putString(K_CREATE_PATH, createPath.trim())
                .putString(K_TOKEN_PATH, tokenPath.trim())
                .apply();
    }

    public void saveToken(String token, String username) {
        prefs.edit().putString(K_TOKEN, token).putString(K_USERNAME, username).apply();
    }

    /** 이미지 URL 이 상대 경로(/media/...)로 올 때 서버 주소를 붙인다 */
    public String resolve(String url) {
        if (url == null || url.isEmpty() || url.equals("null")) return "";
        if (url.startsWith("http://") || url.startsWith("https://")) return url;
        return getBaseUrl() + ensureSlash(url);
    }

    private static String trimSlash(String s) {
        while (s.endsWith("/")) s = s.substring(0, s.length() - 1);
        return s;
    }

    private static String ensureSlash(String path) {
        return path.startsWith("/") ? path : "/" + path;
    }
}
