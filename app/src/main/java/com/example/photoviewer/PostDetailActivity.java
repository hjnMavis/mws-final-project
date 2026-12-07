package com.example.photoviewer;

import android.graphics.Bitmap;
import android.os.Bundle;
import android.os.Handler;
import android.os.Looper;
import android.view.View;
import android.widget.ImageView;
import android.widget.ProgressBar;
import android.widget.TextView;

import androidx.appcompat.app.AppCompatActivity;

import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

/** 게시물 상세 보기: 원본 해상도 이미지를 REST API 이미지 URL 에서 다시 받아 보여 준다 */
public class PostDetailActivity extends AppCompatActivity {
    public static final String EXTRA_TITLE = "title";
    public static final String EXTRA_TEXT = "text";
    public static final String EXTRA_AUTHOR = "author";
    public static final String EXTRA_CREATED = "created";
    public static final String EXTRA_PUBLISHED = "published";
    public static final String EXTRA_IMAGE_URL = "image_url";
    public static final String EXTRA_DETECTION = "detection";

    private final ExecutorService executor = Executors.newSingleThreadExecutor();
    private final Handler main = new Handler(Looper.getMainLooper());

    @Override
    protected void onCreate(Bundle savedInstanceState) {
        super.onCreate(savedInstanceState);
        setContentView(R.layout.activity_post_detail);
        if (getSupportActionBar() != null) getSupportActionBar().setDisplayHomeAsUpEnabled(true);

        String title = getIntent().getStringExtra(EXTRA_TITLE);
        String text = getIntent().getStringExtra(EXTRA_TEXT);
        String author = getIntent().getStringExtra(EXTRA_AUTHOR);
        String created = getIntent().getStringExtra(EXTRA_CREATED);
        String published = getIntent().getStringExtra(EXTRA_PUBLISHED);
        String imageUrl = getIntent().getStringExtra(EXTRA_IMAGE_URL);

        ((TextView) findViewById(R.id.detailTitle)).setText(title);
        ((TextView) findViewById(R.id.detailText)).setText(text);
        StringBuilder meta = new StringBuilder();
        if (author != null && !author.isEmpty()) meta.append("작성자: ").append(author).append('\n');
        meta.append("작성일: ").append(Post.shortDate(created)).append('\n');
        meta.append("게시일: ").append(published == null || published.isEmpty() ? "미게시" : Post.shortDate(published)).append('\n');
        String detection = getIntent().getStringExtra(EXTRA_DETECTION);
        if (detection != null && !detection.isEmpty()) meta.append(detection).append('\n');
        meta.append("이미지: ").append(imageUrl);
        ((TextView) findViewById(R.id.detailMeta)).setText(meta.toString());

        ImageView imageView = findViewById(R.id.detailImage);
        ProgressBar progress = findViewById(R.id.detailProgress);
        ApiClient api = new ApiClient(new ApiConfig(this));
        executor.execute(() -> {
            Bitmap bmp = null;
            try {
                bmp = api.downloadBitmap(imageUrl, 2048);
            } catch (Exception e) {
                e.printStackTrace();
            }
            final Bitmap result = bmp;
            main.post(() -> {
                progress.setVisibility(View.GONE);
                if (result != null) imageView.setImageBitmap(result);
                else imageView.setImageResource(android.R.drawable.ic_menu_report_image);
            });
        });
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
