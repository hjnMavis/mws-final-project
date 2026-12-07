package com.example.photoviewer;

import android.content.Context;
import android.content.SharedPreferences;
import android.net.Uri;

import java.util.ArrayList;
import java.util.Arrays;
import java.util.LinkedHashSet;
import java.util.List;
import java.util.Set;

/**
 * F2 (Client): 검출 객체별 필터 조건.
 * 서버 /api/images/ 와 /api/images/stats/ 의 쿼리 파라미터(label, date_from, date_to, min_count)로 바뀐다.
 * 조건은 SharedPreferences 에 저장되어 앱을 다시 켜도 유지된다.
 */
public class ImageFilter {
    private static final String PREFS = "photoblog_filter";

    public final Set<String> labels = new LinkedHashSet<>();
    public String dateFrom = "";   // YYYY-MM-DD (서울 시간)
    public String dateTo = "";
    public int minCount = 0;       // 0 이면 조건 없음

    public boolean isEmpty() {
        return labels.isEmpty() && dateFrom.isEmpty() && dateTo.isEmpty() && minCount <= 0;
    }

    /** "label=person,dog&date_from=...&min_count=2" (앞에 ? / & 없음, 조건 없으면 빈 문자열) */
    public String toQuery() {
        Uri.Builder b = new Uri.Builder();
        if (!labels.isEmpty()) b.appendQueryParameter("label", String.join(",", labels));
        if (!dateFrom.isEmpty()) b.appendQueryParameter("date_from", dateFrom);
        if (!dateTo.isEmpty()) b.appendQueryParameter("date_to", dateTo);
        if (minCount > 0) b.appendQueryParameter("min_count", String.valueOf(minCount));
        String q = b.build().getEncodedQuery();
        return q == null ? "" : q;
    }

    /** 기존 URL 에 필터 쿼리를 붙인다 */
    public static String appendQuery(String url, String query) {
        if (query == null || query.isEmpty()) return url;
        return url + (url.contains("?") ? "&" : "?") + query;
    }

    /** 메인 화면 필터 막대에 보여 줄 한 줄 설명 */
    public String describe() {
        List<String> parts = new ArrayList<>();
        if (!labels.isEmpty()) parts.add(String.join(", ", labels));
        if (!dateFrom.isEmpty() || !dateTo.isEmpty()) {
            parts.add((dateFrom.isEmpty() ? "처음" : dateFrom.substring(5)) + " ~ "
                    + (dateTo.isEmpty() ? "오늘" : dateTo.substring(5)));
        }
        if (minCount > 0) parts.add(minCount + "개 이상");
        return parts.isEmpty() ? "전체" : String.join("  ·  ", parts);
    }

    public static ImageFilter load(Context context) {
        SharedPreferences p = context.getSharedPreferences(PREFS, Context.MODE_PRIVATE);
        ImageFilter f = new ImageFilter();
        String labels = p.getString("labels", "");
        if (!labels.isEmpty()) f.labels.addAll(Arrays.asList(labels.split(",")));
        f.dateFrom = p.getString("date_from", "");
        f.dateTo = p.getString("date_to", "");
        f.minCount = p.getInt("min_count", 0);
        return f;
    }

    public void save(Context context) {
        context.getSharedPreferences(PREFS, Context.MODE_PRIVATE).edit()
                .putString("labels", String.join(",", labels))
                .putString("date_from", dateFrom)
                .putString("date_to", dateTo)
                .putInt("min_count", minCount)
                .apply();
    }

    public static void clear(Context context) {
        new ImageFilter().save(context);
    }
}
