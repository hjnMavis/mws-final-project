package com.example.photoviewer;

import android.content.Intent;
import android.os.AsyncTask;
import android.os.Bundle;
import android.view.Menu;
import android.view.MenuItem;
import android.view.View;
import android.widget.TextView;
import android.widget.Toast;

import androidx.activity.result.ActivityResultLauncher;
import androidx.activity.result.contract.ActivityResultContracts;
import androidx.appcompat.app.AppCompatActivity;
import androidx.appcompat.widget.SearchView;
import androidx.recyclerview.widget.LinearLayoutManager;
import androidx.recyclerview.widget.RecyclerView;
import androidx.swiperefreshlayout.widget.SwipeRefreshLayout;

import java.util.ArrayList;
import java.util.Collections;
import java.util.List;

/**
 * 강의 자료 ch05 MainActivity.
 *  - [동기화] onClickDownload : CloadImage(AsyncTask) 로 REST API 목록 + 이미지 다운로드 -> RecyclerView
 *  - [새로운 이미지 게시] onClickUpload : 게시물 작성 화면(UploadActivity) -> PutPost 로 multipart 업로드
 */
public class MainActivity extends AppCompatActivity {

    TextView textView;
    RecyclerView recyclerView;
    SwipeRefreshLayout swipeRefresh;
    ImageAdapter adapter;
    ApiConfig config;
    String currentQuery = "";

    CloadImage taskDownload;

    // 게시물 작성 화면에서 업로드가 끝나면 목록을 다시 동기화한다
    // F2: 필터·통계 화면에서 조건을 적용하면 서버에서 거른 목록을 다시 받는다
    private final ActivityResultLauncher<Intent> filterLauncher = registerForActivityResult(
            new ActivityResultContracts.StartActivityForResult(), result -> {
                if (result.getResultCode() == RESULT_OK) {
                    updateFilterBar();
                    startDownload();
                }
            });

    private final ActivityResultLauncher<Intent> uploadLauncher = registerForActivityResult(
            new ActivityResultContracts.StartActivityForResult(), result -> {
                if (result.getResultCode() == RESULT_OK) {
                    startDownload();
                }
            });

    @Override
    protected void onCreate(Bundle savedInstanceState) {
        super.onCreate(savedInstanceState);
        setContentView(R.layout.activity_main);

        config = new ApiConfig(this);
        textView = findViewById(R.id.textView);
        recyclerView = findViewById(R.id.recyclerView);
        recyclerView.setLayoutManager(new LinearLayoutManager(this));
        swipeRefresh = findViewById(R.id.swipeRefresh);
        swipeRefresh.setOnRefreshListener(this::startDownload); // 당겨서 새로고침

        findViewById(R.id.textFilter).setOnClickListener(v -> openFilter());
        updateServerInfo();
    }

    @Override
    protected void onResume() {
        super.onResume();
        updateServerInfo();
        updateFilterBar();
    }

    /** F2: 적용 중인 필터 조건을 목록 위에 표시 (누르면 필터 화면) */
    private void updateFilterBar() {
        TextView bar = findViewById(R.id.textFilter);
        ImageFilter f = ImageFilter.load(this);
        if (f.isEmpty() || !config.isNewApi()) {
            bar.setVisibility(View.GONE);
        } else {
            bar.setText("필터: " + f.describe() + "  ›");
            bar.setVisibility(View.VISIBLE);
        }
    }

    private void openFilter() {
        filterLauncher.launch(new Intent(this, FilterActivity.class));
    }

    private void updateServerInfo() {
        TextView serverView = findViewById(R.id.textServer);
        String auth = config.hasToken() ? "토큰 인증 (" + config.getAuthScheme() + ")" : "토큰 없음";
        serverView.setText("서버: " + config.getBaseUrl() + "  ·  " + auth);
    }

    public void onClickDownload(View v) {
        startDownload();
        Toast.makeText(getApplicationContext(), "Download", Toast.LENGTH_SHORT).show();
    }

    private void startDownload() {
        if (taskDownload != null && taskDownload.getStatus() == AsyncTask.Status.RUNNING) {
            taskDownload.cancel(true);
        }
        taskDownload = new CloadImage();
        taskDownload.execute(config.listUrl());
    }

    public void onClickUpload(View v) {
        if (!config.hasToken()) {
            Toast.makeText(this, "업로드하려면 설정에서 로그인(토큰 발급)이 필요합니다", Toast.LENGTH_LONG).show();
            startActivity(new Intent(this, SettingsActivity.class));
            return;
        }
        uploadLauncher.launch(new Intent(this, UploadActivity.class));
    }

    // ---------------------------------------------------------------- 메뉴: 검색, 설정
    @Override
    public boolean onCreateOptionsMenu(Menu menu) {
        getMenuInflater().inflate(R.menu.menu_main, menu);
        SearchView searchView = (SearchView) menu.findItem(R.id.action_search).getActionView();
        searchView.setQueryHint("제목·본문 검색");
        searchView.setOnQueryTextListener(new SearchView.OnQueryTextListener() {
            @Override
            public boolean onQueryTextSubmit(String query) {
                applyFilter(query);
                return true;
            }

            @Override
            public boolean onQueryTextChange(String newText) {
                applyFilter(newText);
                return true;
            }
        });
        return true;
    }

    @Override
    public boolean onOptionsItemSelected(MenuItem item) {
        if (item.getItemId() == R.id.action_filter) {
            openFilter();
            return true;
        }
        if (item.getItemId() == R.id.action_settings) {
            startActivity(new Intent(this, SettingsActivity.class));
            return true;
        }
        return super.onOptionsItemSelected(item);
    }

    private void applyFilter(String query) {
        currentQuery = query == null ? "" : query;
        if (adapter == null) return;
        int shown = adapter.filter(currentQuery);
        if (!currentQuery.trim().isEmpty()) {
            textView.setText("검색 \"" + currentQuery.trim() + "\" : " + shown + "건");
        } else {
            textView.setText("이미지 로드 성공! (게시물 " + shown + "건)");
        }
    }

    private void openDetail(Post post) {
        Intent intent = new Intent(this, PostDetailActivity.class);
        intent.putExtra(PostDetailActivity.EXTRA_TITLE, post.title);
        intent.putExtra(PostDetailActivity.EXTRA_TEXT, post.text);
        intent.putExtra(PostDetailActivity.EXTRA_AUTHOR, post.author);
        intent.putExtra(PostDetailActivity.EXTRA_CREATED, post.createdDate);
        intent.putExtra(PostDetailActivity.EXTRA_PUBLISHED, post.publishedDate);
        // 신규 API 는 인증된 이미지 획득 주소(/api/images/<id>/image/)를 우선 사용
        intent.putExtra(PostDetailActivity.EXTRA_IMAGE_URL,
                post.imageFileUrl.isEmpty() ? post.imageUrl : post.imageFileUrl);
        intent.putExtra(PostDetailActivity.EXTRA_DETECTION, detectionText(post));
        startActivity(intent);
    }

    private static String detectionText(Post post) {
        if (post.label.isEmpty()) return "";
        StringBuilder sb = new StringBuilder("검출 객체: ").append(post.label);
        if (post.count > 0) sb.append(" (").append(post.count).append("개)");
        if (post.confidence >= 0) sb.append(String.format(java.util.Locale.US, ", 신뢰도 %.0f%%", post.confidence * 100));
        if (!post.source.isEmpty()) sb.append("\n카메라: ").append(post.source);
        return sb.toString();
    }

    // ---------------------------------------------------------------- 다운로드 (강의 자료 21~23p)
    private class CloadImage extends AsyncTask<String, Integer, List<Post>> {
        private String error;
        private int newCount = 0;
        private int serverTotal = 0;

        @Override
        protected void onPreExecute() {
            swipeRefresh.setRefreshing(true);
            textView.setText("동기화 중...");
        }

        @Override
        protected List<Post> doInBackground(String... urls) {
            List<Post> postList = new ArrayList<>();
            ApiClient api = new ApiClient(config);
            try {
                // ch05: GET /api_root/Post/ -> JSON Array
                // Final: GET /api/images/?page_size=20&label=...&date_from=...&min_count=... (F2, 서버에서 필터)
                String filterQuery = config.isNewApi() ? ImageFilter.load(MainActivity.this).toQuery() : "";
                postList = api.fetchPosts(filterQuery);
                serverTotal = api.lastTotalCount;
                // 최신 게시물이 위로 오도록 정렬
                Collections.sort(postList, (a, b) -> b.sortKey().compareTo(a.sortKey()));
                // 마지막 동기화 이후 올라온 게시물에 NEW 표시 (id 가 있는 API 에서만)
                // (필터 적용 중에는 일부만 받으므로 NEW 기준 id 를 바꾸지 않는다)
                int lastSeen = filterQuery.isEmpty() ? config.getLastSeenId() : -1;
                int maxId = lastSeen;
                newCount = 0;
                for (Post p : postList) {
                    if (lastSeen >= 0 && p.id > lastSeen) {
                        p.isNew = true;
                        newCount++;
                    }
                    maxId = Math.max(maxId, p.id);
                }
                if (maxId >= 0 && filterQuery.isEmpty()) config.setLastSeenId(maxId);
                // 배열 내 모든 이미지 다운로드
                for (int i = 0; i < postList.size(); i++) {
                    if (isCancelled()) break;
                    Post post = postList.get(i);
                    if (!post.imageUrl.isEmpty()) {
                        try {
                            post.bitmap = api.downloadBitmap(post.imageUrl, 1080);
                        } catch (Exception e) {
                            e.printStackTrace(); // 이미지 1개 실패는 목록 전체 실패로 보지 않는다
                        }
                    }
                    publishProgress(i + 1, postList.size());
                }
            } catch (ApiClient.ApiException e) {
                error = e.code == 401 || e.code == 403
                        ? (config.hasToken() ? "인증 실패 (" + e.code + "): 설정에서 토큰을 확인하세요"
                                             : "로그인이 필요합니다: 오른쪽 위 설정에서 로그인하세요")
                        : "서버 오류: " + e.getMessage();
            } catch (Exception e) {
                e.printStackTrace();
                error = "연결 실패: " + e.getClass().getSimpleName() + " " + e.getMessage();
            }
            return postList;
        }

        @Override
        protected void onProgressUpdate(Integer... values) {
            textView.setText("이미지 다운로드 중... " + values[0] + " / " + values[1]);
        }

        @Override
        protected void onPostExecute(List<Post> posts) {
            swipeRefresh.setRefreshing(false);
            if (error != null) {
                textView.setText(error);
                return;
            }
            adapter = new ImageAdapter(posts);
            adapter.setOnItemClickListener(MainActivity.this::openDetail);
            recyclerView.setAdapter(adapter);
            if (posts.isEmpty()) {
                textView.setText(ImageFilter.load(MainActivity.this).isEmpty() || !config.isNewApi()
                        ? "불러올 이미지가 없습니다." : "필터 조건에 맞는 이미지가 없습니다.");
            } else {
                applyFilter(currentQuery);
                if (serverTotal > posts.size()) {
                    textView.append("  ·  서버 " + serverTotal + "건 중 최신 " + posts.size() + "건");
                }
                if (newCount > 0) {
                    textView.append("  ·  새 게시물 " + newCount + "건");
                }
            }
        }
    }
}
