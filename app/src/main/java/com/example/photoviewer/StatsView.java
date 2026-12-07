package com.example.photoviewer;

import android.content.Context;
import android.graphics.Color;
import android.graphics.Typeface;
import android.util.AttributeSet;
import android.util.TypedValue;
import android.view.Gravity;
import android.widget.FrameLayout;
import android.widget.LinearLayout;
import android.widget.TextView;

/**
 * F2 (Client): 통계 요약 카드.
 * 상단에 전체 / 오늘 / 객체 종류 수 3칸, 아래에 객체별 건수 막대(많은 순, 최대 8개).
 */
public class StatsView extends LinearLayout {
    private static final int MAX_BARS = 8;
    private static final int BAR_COLOR = Color.parseColor("#3949AB");
    private static final int TRACK_COLOR = Color.parseColor("#E8EAF6");

    public StatsView(Context context) { this(context, null); }

    public StatsView(Context context, AttributeSet attrs) {
        super(context, attrs);
        setOrientation(VERTICAL);
    }

    public void showMessage(String message) {
        removeAllViews();
        addView(text(message, 14, false));
    }

    public void bind(ImageStats stats, String title) {
        removeAllViews();
        addView(text(title, 13, true));

        LinearLayout tiles = new LinearLayout(getContext());
        tiles.setOrientation(HORIZONTAL);
        tiles.addView(tile("전체", stats.total), tileParams());
        tiles.addView(tile("오늘", stats.todayCount()), tileParams());
        tiles.addView(tile("객체 종류", stats.byLabel.size()), tileParams());
        addView(tiles);

        if (stats.byLabel.isEmpty()) {
            addView(text("검출 객체(label)가 있는 게시물이 없습니다", 13, false));
            return;
        }
        int max = 1;
        for (ImageStats.Entry e : stats.byLabel) max = Math.max(max, e.count);
        int shown = Math.min(MAX_BARS, stats.byLabel.size());
        for (int i = 0; i < shown; i++) {
            addView(bar(stats.byLabel.get(i), max));
        }
        if (stats.byLabel.size() > shown) {
            addView(text("외 " + (stats.byLabel.size() - shown) + "종", 12, false));
        }
    }

    private LinearLayout tile(String label, int value) {
        LinearLayout t = new LinearLayout(getContext());
        t.setOrientation(VERTICAL);
        t.setGravity(Gravity.CENTER);
        t.setPadding(0, dp(8), 0, dp(8));
        TextView v = text(String.valueOf(value), 22, true);
        v.setGravity(Gravity.CENTER);
        v.setTextColor(BAR_COLOR);
        TextView l = text(label, 12, false);
        l.setGravity(Gravity.CENTER);
        t.addView(v);
        t.addView(l);
        return t;
    }

    private LayoutParams tileParams() {
        return new LayoutParams(0, LayoutParams.WRAP_CONTENT, 1f);
    }

    private LinearLayout bar(ImageStats.Entry e, int max) {
        LinearLayout row = new LinearLayout(getContext());
        row.setOrientation(HORIZONTAL);
        row.setGravity(Gravity.CENTER_VERTICAL);
        row.setPadding(0, dp(3), 0, dp(3));

        TextView name = text(e.key, 13, false);
        name.setSingleLine(true);
        row.addView(name, new LayoutParams(dp(96), LayoutParams.WRAP_CONTENT));

        FrameLayout track = new FrameLayout(getContext());
        track.setBackgroundColor(TRACK_COLOR);
        LinearLayout fill = new LinearLayout(getContext());
        fill.setBackgroundColor(BAR_COLOR);
        // 막대 길이는 최대값 대비 비율 (weight 사용)
        LinearLayout inner = new LinearLayout(getContext());
        inner.setOrientation(HORIZONTAL);
        inner.addView(fill, new LayoutParams(0, dp(12), e.count));
        inner.addView(new android.view.View(getContext()), new LayoutParams(0, dp(12), max - e.count));
        track.addView(inner, new FrameLayout.LayoutParams(FrameLayout.LayoutParams.MATCH_PARENT, dp(12)));
        row.addView(track, new LayoutParams(0, dp(12), 1f));

        TextView count = text(String.valueOf(e.count), 13, true);
        count.setGravity(Gravity.END);
        row.addView(count, new LayoutParams(dp(44), LayoutParams.WRAP_CONTENT));
        return row;
    }

    private TextView text(String s, int sp, boolean bold) {
        TextView t = new TextView(getContext());
        t.setText(s);
        t.setTextSize(TypedValue.COMPLEX_UNIT_SP, sp);
        if (bold) t.setTypeface(Typeface.DEFAULT_BOLD);
        return t;
    }

    private int dp(int v) {
        return Math.round(v * getResources().getDisplayMetrics().density);
    }
}
