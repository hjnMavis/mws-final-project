package com.example.photoviewer;

import org.json.JSONArray;
import org.json.JSONException;
import org.json.JSONObject;

import java.time.LocalDate;
import java.time.ZoneId;
import java.util.ArrayList;
import java.util.List;

/** F2 (Client): GET /api/images/stats/ 응답 {total, latest_id, latest_created_date, by_label[], by_day[]} */
public class ImageStats {
    public static class Entry {
        public final String key;
        public final int count;
        Entry(String key, int count) { this.key = key; this.count = count; }
    }

    public int total;
    public int latestId = -1;
    public String latestCreatedDate = "";
    public final List<Entry> byLabel = new ArrayList<>();
    public final List<Entry> byDay = new ArrayList<>();

    public static ImageStats fromJson(JSONObject o) throws JSONException {
        ImageStats s = new ImageStats();
        s.total = o.optInt("total", 0);
        s.latestId = o.isNull("latest_id") ? -1 : o.optInt("latest_id", -1);
        s.latestCreatedDate = o.isNull("latest_created_date") ? "" : o.optString("latest_created_date", "");
        JSONArray labels = o.optJSONArray("by_label");
        if (labels != null) {
            for (int i = 0; i < labels.length(); i++) {
                JSONObject e = labels.getJSONObject(i);
                s.byLabel.add(new Entry(e.optString("label"), e.optInt("count")));
            }
        }
        JSONArray days = o.optJSONArray("by_day");
        if (days != null) {
            for (int i = 0; i < days.length(); i++) {
                JSONObject e = days.getJSONObject(i);
                s.byDay.add(new Entry(e.optString("date"), e.optInt("count")));
            }
        }
        return s;
    }

    /** 오늘(서울 시간) 올라온 게시물 수 */
    public int todayCount() {
        String today = LocalDate.now(ZoneId.of("Asia/Seoul")).toString();
        for (Entry e : byDay) {
            if (today.equals(e.key)) return e.count;
        }
        return 0;
    }
}
