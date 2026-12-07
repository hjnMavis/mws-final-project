package com.example.photoviewer;

import android.graphics.Bitmap;

import org.json.JSONObject;

/** 서버 Post 1건 (REST API JSON 객체) + 다운로드한 이미지 */
public class Post {
    public int id = -1;
    public String author = "";
    public String title = "";
    public String text = "";
    public String createdDate = "";
    public String publishedDate = "";
    public String imageUrl = "";
    /** 신규 API(/api/images/)의 인증 이미지 획득 주소 (/api/images/<id>/image/) */
    public String imageFileUrl = "";
    // Edge(YOLO) 가 보내는 검출 정보 (신규 서버 필드, 없으면 빈 값)
    public String label = "";
    public int count = 0;
    public double confidence = -1;
    public String source = "";
    /** 마지막으로 확인한 게시물 이후 새로 올라온 게시물인지 */
    public boolean isNew = false;
    public Bitmap bitmap;

    public static Post fromJson(JSONObject o, ApiConfig config) {
        Post p = new Post();
        p.id = o.optInt("id", -1);
        Object author = o.opt("author");
        if (author instanceof JSONObject) {
            p.author = ((JSONObject) author).optString("username", "");
        } else if (author != null && author != JSONObject.NULL) {
            p.author = String.valueOf(author);
        }
        p.title = optStr(o, "title");
        p.text = optStr(o, "text");
        p.createdDate = optStr(o, "created_date");
        p.publishedDate = optStr(o, "published_date");
        p.imageUrl = config.resolve(optStr(o, "image"));
        p.imageFileUrl = config.resolve(optStr(o, "image_file_url"));
        p.label = optStr(o, "label");
        p.count = o.optInt("count", 0);
        p.confidence = o.isNull("confidence") ? -1 : o.optDouble("confidence", -1);
        p.source = optStr(o, "source");
        return p;
    }

    private static String optStr(JSONObject o, String key) {
        if (!o.has(key) || o.isNull(key)) return "";
        return o.optString(key, "");
    }

    /** 2026-12-08T10:15:30.123+09:00 -> 2026-12-08 10:15 */
    public static String shortDate(String iso) {
        if (iso == null || iso.length() < 16) return iso == null ? "" : iso;
        return iso.substring(0, 10) + " " + iso.substring(11, 16);
    }

    /** 정렬 기준: 게시일, 없으면 작성일 */
    public String sortKey() {
        return publishedDate.isEmpty() ? createdDate : publishedDate;
    }

    public boolean matches(String query) {
        if (query == null || query.trim().isEmpty()) return true;
        String q = query.trim().toLowerCase();
        return title.toLowerCase().contains(q) || text.toLowerCase().contains(q)
                || author.toLowerCase().contains(q) || label.toLowerCase().contains(q);
    }
}
