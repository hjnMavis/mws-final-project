package com.example.photoviewer;

import android.app.DatePickerDialog;
import android.os.Bundle;
import android.os.Handler;
import android.os.Looper;
import android.text.Editable;
import android.text.TextWatcher;
import android.widget.Button;
import android.widget.EditText;
import android.widget.TextView;
import android.widget.Toast;

import androidx.appcompat.app.AppCompatActivity;

import com.google.android.material.chip.Chip;
import com.google.android.material.chip.ChipGroup;

import java.time.LocalDate;
import java.time.ZoneId;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

/**
 * F2 (Client): 검출 객체별 필터·통계 화면.
 *  1. GET /api/images/stats/ 로 전체 통계(전체·오늘·객체별 건수)를 보여 주고, by_label 로 객체 칩을 만든다.
 *  2. 객체(여러 개), 기간(date_from~date_to), 최소 객체 수(min_count)를 고르면
 *     같은 조건의 stats 를 다시 불러 "조건에 맞는 게시물 N건" 을 미리 보여 준다.
 *  3. [적용] 하면 조건을 저장하고, 메인 화면이 /api/images/?label=... 로 서버에서 거른 목록만 받는다.
 */
public class FilterActivity extends AppCompatActivity {

    StatsView statsView;
    ChipGroup chipGroup;
    Button btnDateFrom, btnDateTo;
    EditText editMinCount;
    TextView textPreview;
    ApiClient api;
    ImageFilter filter;

    private final ExecutorService executor = Executors.newSingleThreadExecutor();
    private final Handler main = new Handler(Looper.getMainLooper());
    private Runnable pendingPreview;

    @Override
    protected void onCreate(Bundle savedInstanceState) {
        super.onCreate(savedInstanceState);
        setContentView(R.layout.activity_filter);
        if (getSupportActionBar() != null) getSupportActionBar().setDisplayHomeAsUpEnabled(true);

        ApiConfig config = new ApiConfig(this);
        api = new ApiClient(config);
        filter = ImageFilter.load(this);

        statsView = findViewById(R.id.statsView);
        chipGroup = findViewById(R.id.chipLabels);
        btnDateFrom = findViewById(R.id.btnDateFrom);
        btnDateTo = findViewById(R.id.btnDateTo);
        editMinCount = findViewById(R.id.editMinCount);
        textPreview = findViewById(R.id.textPreview);

        if (!config.isNewApi()) {
            statsView.showMessage("필터·통계는 신규 이미지 API(/api/images/)에서만 동작합니다.\n설정에서 \"신규 이미지 API\" 를 선택하세요.");
        }

        btnDateFrom.setOnClickListener(v -> pickDate(true));
        btnDateTo.setOnClickListener(v -> pickDate(false));
        findViewById(R.id.btnDateClear).setOnClickListener(v -> {
            filter.dateFrom = "";
            filter.dateTo = "";
            updateDateButtons();
            schedulePreview();
        });
        if (filter.minCount > 0) editMinCount.setText(String.valueOf(filter.minCount));
        editMinCount.addTextChangedListener(new TextWatcher() {
            @Override public void beforeTextChanged(CharSequence s, int a, int b, int c) { }
            @Override public void onTextChanged(CharSequence s, int a, int b, int c) { }
            @Override public void afterTextChanged(Editable s) {
                filter.minCount = parseInt(s.toString());
                schedulePreview();
            }
        });
        findViewById(R.id.btnApply).setOnClickListener(v -> {
            filter.save(this);
            setResult(RESULT_OK);
            finish();
        });
        findViewById(R.id.btnReset).setOnClickListener(v -> {
            ImageFilter.clear(this);
            setResult(RESULT_OK);
            finish();
        });
        updateDateButtons();
        if (config.isNewApi()) loadOverallStats();
    }

    /** 전체 통계(조건 없음) -> 요약 카드 + 객체 칩 */
    private void loadOverallStats() {
        statsView.showMessage("통계 불러오는 중...");
        executor.execute(() -> {
            ImageStats stats = null;
            String error = null;
            try {
                stats = api.fetchStats("");
            } catch (ApiClient.ApiException e) {
                error = (e.code == 401 || e.code == 403) ? "인증 실패: 설정에서 로그인하세요" : "통계 오류: " + e.getMessage();
            } catch (Exception e) {
                error = "연결 실패: " + e.getMessage();
            }
            final ImageStats s = stats;
            final String err = error;
            main.post(() -> {
                if (isFinishing()) return;
                if (err != null) {
                    statsView.showMessage(err);
                    return;
                }
                statsView.bind(s, "전체 통계 (/api/images/stats/)");
                buildChips(s);
                schedulePreview();
            });
        });
    }

    private void buildChips(ImageStats stats) {
        chipGroup.removeAllViews();
        for (ImageStats.Entry e : stats.byLabel) {
            Chip chip = new Chip(this);
            chip.setText(e.key + " (" + e.count + ")");
            chip.setCheckable(true);
            chip.setChecked(filter.labels.contains(e.key));
            chip.setOnCheckedChangeListener((b, checked) -> {
                if (checked) filter.labels.add(e.key);
                else filter.labels.remove(e.key);
                schedulePreview();
            });
            chipGroup.addView(chip);
        }
    }

    private void pickDate(boolean from) {
        String current = from ? filter.dateFrom : filter.dateTo;
        LocalDate d = current.isEmpty() ? LocalDate.now(ZoneId.of("Asia/Seoul")) : LocalDate.parse(current);
        new DatePickerDialog(this, (view, y, m, day) -> {
            String value = LocalDate.of(y, m + 1, day).toString();
            if (from) filter.dateFrom = value;
            else filter.dateTo = value;
            updateDateButtons();
            schedulePreview();
        }, d.getYear(), d.getMonthValue() - 1, d.getDayOfMonth()).show();
    }

    private void updateDateButtons() {
        btnDateFrom.setText(filter.dateFrom.isEmpty() ? "시작일" : filter.dateFrom);
        btnDateTo.setText(filter.dateTo.isEmpty() ? "종료일" : filter.dateTo);
    }

    /** 조건이 바뀔 때마다(0.4초 모아서) 같은 조건의 stats 로 결과 건수를 미리 보여 준다 */
    private void schedulePreview() {
        if (pendingPreview != null) main.removeCallbacks(pendingPreview);
        pendingPreview = this::loadPreview;
        main.postDelayed(pendingPreview, 400);
    }

    private void loadPreview() {
        if (!new ApiConfig(this).isNewApi()) return;
        final String query = filter.toQuery();
        textPreview.setText("조건 확인 중...");
        executor.execute(() -> {
            String msg;
            try {
                ImageStats s = api.fetchStats(query);
                msg = "조건에 맞는 게시물 " + s.total + "건 (오늘 " + s.todayCount() + "건)";
            } catch (ApiClient.ApiException e) {
                msg = e.code == 400 ? "조건 값이 올바르지 않습니다: " + e.getMessage() : "오류: " + e.getMessage();
            } catch (Exception e) {
                msg = "연결 실패: " + e.getMessage();
            }
            final String m = msg;
            main.post(() -> {
                if (!isFinishing()) textPreview.setText(m + "\n조건: " + filter.describe());
            });
        });
    }

    private static int parseInt(String s) {
        try {
            return Math.max(0, Integer.parseInt(s.trim()));
        } catch (NumberFormatException e) {
            return 0;
        }
    }

    @Override
    public boolean onSupportNavigateUp() {
        finish();
        return true;
    }

    @Override
    protected void onDestroy() {
        super.onDestroy();
        executor.shutdownNow();
    }
}
