package com.example.photoviewer;

import android.graphics.Bitmap;
import android.graphics.BitmapFactory;

import org.json.JSONArray;
import org.json.JSONException;
import org.json.JSONObject;

import java.io.ByteArrayOutputStream;
import java.io.DataOutputStream;
import java.io.IOException;
import java.io.InputStream;
import java.net.HttpURLConnection;
import java.net.URL;
import java.net.URLEncoder;
import java.nio.charset.StandardCharsets;
import java.util.ArrayList;
import java.util.List;
import java.util.Map;

/**
 * Photo Blog 서버 REST API 호출 계층.
 *  - GET  {list}   : 게시물 목록 (JSON Array, 또는 페이지네이션 {"results": [...]})
 *  - POST {create} : 게시물 업로드 (multipart: title, text, created_date, published_date, image)
 *  - POST {token}  : username/password 로 토큰 발급 ({"token": "..."})
 * 엔드포인트 경로와 인증 방식은 ApiConfig 에서 바꾼다.
 */
public class ApiClient {
    private static final int TIMEOUT_MS = 10000;
    private static final int MAX_PAGES = 5;
    private static final int PAGE_SIZE = 20;
    private final ApiConfig config;

    public ApiClient(ApiConfig config) {
        this.config = config;
    }

    public static class ApiException extends IOException {
        public final int code;
        public ApiException(int code, String message) {
            super(message);
            this.code = code;
        }
    }

    // ---------------------------------------------------------------- 목록
    /**
     * 목록 조회. ch05 API(/api_root/Post/)는 JSON 배열 한 번에,
     * 신규 API(/api/images/)는 {"count", "next", "results"} 페이지를 next 가 없을 때까지 따라간다.
     */
    public List<Post> fetchPosts() throws IOException, JSONException {
        return fetchPosts("");
    }

    /** 서버 전체 건수 (페이지 응답의 count). 배열 응답이면 받은 개수 */
    public int lastTotalCount = 0;

    /**
     * F2: 필터 쿼리(label, date_from, date_to, min_count)를 붙여 서버에서 거른 목록만 받는다.
     * 신규 API 는 page_size=20 으로 최대 MAX_PAGES 쪽까지만 받는다.
     */
    public List<Post> fetchPosts(String filterQuery) throws IOException, JSONException {
        List<Post> posts = new ArrayList<>();
        String url = config.listUrl();
        if (config.isNewApi()) {
            url = ImageFilter.appendQuery(url, "page_size=" + PAGE_SIZE);
            url = ImageFilter.appendQuery(url, filterQuery);
        }
        lastTotalCount = -1;
        int pages = 0;
        while (url != null && pages < MAX_PAGES) {
            pages++;
            HttpURLConnection conn = open(url, "GET");
            conn.setRequestProperty("Accept", "application/json");
            int code = conn.getResponseCode();
            String body = readBody(conn, code);
            conn.disconnect();
            if (code != HttpURLConnection.HTTP_OK) {
                throw new ApiException(code, "HTTP " + code + " " + shorten(body));
            }
            JSONArray aryJson;
            String trimmed = body.trim();
            url = null;
            if (trimmed.startsWith("[")) {
                aryJson = new JSONArray(trimmed);
            } else {
                JSONObject obj = new JSONObject(trimmed);
                aryJson = obj.optJSONArray("results");
                if (aryJson == null) aryJson = new JSONArray();
                if (lastTotalCount < 0) lastTotalCount = obj.optInt("count", -1);
                if (!obj.isNull("next")) url = config.resolve(obj.optString("next", ""));
                if (url != null && url.isEmpty()) url = null;
            }
            for (int i = 0; i < aryJson.length(); i++) {
                posts.add(Post.fromJson(aryJson.getJSONObject(i), config));
            }
        }
        if (lastTotalCount < 0) lastTotalCount = posts.size();
        return posts;
    }

    // ---------------------------------------------------------------- 통계 (F2)
    /** GET /api/images/stats/?{filterQuery} */
    public ImageStats fetchStats(String filterQuery) throws IOException, JSONException {
        HttpURLConnection conn = open(ImageFilter.appendQuery(config.statsUrl(), filterQuery), "GET");
        conn.setRequestProperty("Accept", "application/json");
        int code = conn.getResponseCode();
        String body = readBody(conn, code);
        conn.disconnect();
        if (code != HttpURLConnection.HTTP_OK) {
            throw new ApiException(code, "HTTP " + code + " " + shorten(body));
        }
        return ImageStats.fromJson(new JSONObject(body));
    }

    // ---------------------------------------------------------------- 이미지
    /** 이미지 다운로드. maxSize 보다 크면 축소해서 디코딩한다 (메모리 절약) */
    public Bitmap downloadBitmap(String imageUrl, int maxSize) throws IOException {
        if (imageUrl == null || imageUrl.isEmpty()) return null;
        HttpURLConnection conn = open(imageUrl, "GET");
        int code = conn.getResponseCode();
        if (code != HttpURLConnection.HTTP_OK) {
            conn.disconnect();
            return null;
        }
        byte[] bytes;
        try (InputStream imgStream = conn.getInputStream()) {
            bytes = readAll(imgStream);
        } finally {
            conn.disconnect();
        }
        BitmapFactory.Options bounds = new BitmapFactory.Options();
        bounds.inJustDecodeBounds = true;
        BitmapFactory.decodeByteArray(bytes, 0, bytes.length, bounds);
        BitmapFactory.Options opts = new BitmapFactory.Options();
        opts.inSampleSize = 1;
        int longest = Math.max(bounds.outWidth, bounds.outHeight);
        while (maxSize > 0 && longest / (opts.inSampleSize * 2) >= maxSize) {
            opts.inSampleSize *= 2;
        }
        return BitmapFactory.decodeByteArray(bytes, 0, bytes.length, opts);
    }

    // ---------------------------------------------------------------- 업로드
    /** multipart/form-data 로 게시물 생성. 성공 시 서버 응답 JSON 문자열 반환 */
    public String createPost(Map<String, String> fields, byte[] image, String fileName,
                             String mimeType) throws IOException {
        String boundary = "----PhotoViewer" + System.currentTimeMillis();
        String lineEnd = "\r\n";
        HttpURLConnection conn = open(config.createUrl(), "POST");
        conn.setDoOutput(true);
        conn.setRequestProperty("Accept", "application/json");
        conn.setRequestProperty("Content-Type", "multipart/form-data; boundary=" + boundary);

        try (DataOutputStream out = new DataOutputStream(conn.getOutputStream())) {
            for (Map.Entry<String, String> e : fields.entrySet()) {
                out.writeBytes("--" + boundary + lineEnd);
                out.writeBytes("Content-Disposition: form-data; name=\"" + e.getKey() + "\"" + lineEnd);
                out.writeBytes("Content-Type: text/plain; charset=UTF-8" + lineEnd);
                out.writeBytes(lineEnd);
                out.write(e.getValue().getBytes(StandardCharsets.UTF_8));
                out.writeBytes(lineEnd);
            }
            if (image != null) {
                out.writeBytes("--" + boundary + lineEnd);
                out.write(("Content-Disposition: form-data; name=\"image\"; filename=\""
                        + fileName + "\"" + lineEnd).getBytes(StandardCharsets.UTF_8));
                out.writeBytes("Content-Type: " + mimeType + lineEnd);
                out.writeBytes(lineEnd);
                out.write(image);
                out.writeBytes(lineEnd);
            }
            out.writeBytes("--" + boundary + "--" + lineEnd);
            out.flush();
        }

        int code = conn.getResponseCode();
        String body = readBody(conn, code);
        conn.disconnect();
        if (code != HttpURLConnection.HTTP_CREATED && code != HttpURLConnection.HTTP_OK) {
            throw new ApiException(code, "HTTP " + code + " " + shorten(body));
        }
        return body;
    }

    // ---------------------------------------------------------------- 로그인
    /** username/password 로 토큰 발급 (DRF obtain_auth_token) */
    public String obtainToken(String username, String password) throws IOException, JSONException {
        HttpURLConnection conn = (HttpURLConnection) new URL(config.tokenUrl()).openConnection();
        conn.setConnectTimeout(TIMEOUT_MS);
        conn.setReadTimeout(TIMEOUT_MS);
        conn.setRequestMethod("POST");
        conn.setDoOutput(true);
        conn.setRequestProperty("Accept", "application/json");
        conn.setRequestProperty("Content-Type", "application/x-www-form-urlencoded; charset=UTF-8");
        String form = "username=" + URLEncoder.encode(username, "UTF-8")
                + "&password=" + URLEncoder.encode(password, "UTF-8");
        conn.getOutputStream().write(form.getBytes(StandardCharsets.UTF_8));
        int code = conn.getResponseCode();
        String body = readBody(conn, code);
        conn.disconnect();
        if (code != HttpURLConnection.HTTP_OK) {
            throw new ApiException(code, "HTTP " + code + " " + shorten(body));
        }
        JSONObject obj = new JSONObject(body);
        String token = obj.optString("token", obj.optString("access", ""));
        if (token.isEmpty()) throw new ApiException(code, "응답에 token 이 없습니다");
        return token;
    }

    // ---------------------------------------------------------------- 공통
    /** 같은 서버(호스트) 주소인지. PythonAnywhere 처럼 프록시 뒤에서 http 로 돌아오는 주소는 https 로 맞춘다 */
    private String normalize(String url) {
        try {
            URL u = new URL(url), base = new URL(config.getBaseUrl());
            if (u.getHost().equalsIgnoreCase(base.getHost()) && !u.getProtocol().equals(base.getProtocol())
                    && base.getProtocol().equals("https")) {
                return "https" + url.substring(u.getProtocol().length());
            }
        } catch (IOException ignored) {
        }
        return url;
    }

    private boolean sameServer(String url) {
        try {
            return new URL(url).getHost().equalsIgnoreCase(new URL(config.getBaseUrl()).getHost());
        } catch (IOException e) {
            return false;
        }
    }

    private HttpURLConnection open(String url, String method) throws IOException {
        url = normalize(url);
        HttpURLConnection conn = (HttpURLConnection) new URL(url).openConnection();
        conn.setRequestMethod(method);
        conn.setConnectTimeout(TIMEOUT_MS);
        conn.setReadTimeout(TIMEOUT_MS);
        String auth = config.authHeader();
        // 이미지(media) 요청에는 같은 서버일 때만 인증 헤더를 붙인다
        if (auth != null && sameServer(url)) {
            conn.setRequestProperty("Authorization", auth);
        }
        return conn;
    }

    private static String readBody(HttpURLConnection conn, int code) throws IOException {
        InputStream is = code >= 400 ? conn.getErrorStream() : conn.getInputStream();
        if (is == null) return "";
        try (InputStream in = is) {
            return new String(readAll(in), StandardCharsets.UTF_8);
        }
    }

    private static byte[] readAll(InputStream is) throws IOException {
        ByteArrayOutputStream bos = new ByteArrayOutputStream();
        byte[] buf = new byte[8192];
        int n;
        while ((n = is.read(buf)) != -1) bos.write(buf, 0, n);
        return bos.toByteArray();
    }

    private static String shorten(String s) {
        if (s == null) return "";
        return s.length() > 200 ? s.substring(0, 200) + "..." : s;
    }
}
