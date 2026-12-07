package com.example.photoviewer;

import android.os.Bundle;
import android.os.Handler;
import android.os.Looper;
import android.widget.ArrayAdapter;
import android.widget.EditText;
import android.widget.Spinner;
import android.widget.TextView;
import android.widget.Toast;

import androidx.appcompat.app.AppCompatActivity;

import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

/**
 * 서버 연결 설정: 서버 주소(로컬/PythonAnywhere), 인증 방식, 토큰, REST API 경로.
 * 아이디/비밀번호로 로그인하면 /api-token-auth/ 에서 토큰을 받아 저장한다 (토큰을 코드에 넣지 않음).
 */
public class SettingsActivity extends AppCompatActivity {
    private static final String[] SCHEMES = {"JWT", "Token"};

    EditText editBaseUrl, editToken, editUsername, editPassword, editListPath, editCreatePath, editTokenPath;
    Spinner spinnerScheme;
    TextView textLoginStatus;
    ApiConfig config;
    private final ExecutorService executor = Executors.newSingleThreadExecutor();
    private final Handler main = new Handler(Looper.getMainLooper());

    @Override
    protected void onCreate(Bundle savedInstanceState) {
        super.onCreate(savedInstanceState);
        setContentView(R.layout.activity_settings);
        if (getSupportActionBar() != null) getSupportActionBar().setDisplayHomeAsUpEnabled(true);

        config = new ApiConfig(this);
        editBaseUrl = findViewById(R.id.editBaseUrl);
        editToken = findViewById(R.id.editToken);
        editUsername = findViewById(R.id.editUsername);
        editPassword = findViewById(R.id.editPassword);
        editListPath = findViewById(R.id.editListPath);
        editCreatePath = findViewById(R.id.editCreatePath);
        editTokenPath = findViewById(R.id.editTokenPath);
        spinnerScheme = findViewById(R.id.spinnerScheme);
        textLoginStatus = findViewById(R.id.textLoginStatus);

        ArrayAdapter<String> schemeAdapter = new ArrayAdapter<>(this,
                android.R.layout.simple_spinner_dropdown_item, SCHEMES);
        spinnerScheme.setAdapter(schemeAdapter);

        loadValues();

        findViewById(R.id.btnLocal).setOnClickListener(v -> editBaseUrl.setText(ApiConfig.LOCAL_URL));
        findViewById(R.id.btnCloud).setOnClickListener(v -> editBaseUrl.setText(ApiConfig.CLOUD_URL));
        findViewById(R.id.btnApiCh05).setOnClickListener(v -> editListPath.setText(ApiConfig.DEFAULT_LIST_PATH));
        findViewById(R.id.btnApiNew).setOnClickListener(v -> editListPath.setText(ApiConfig.NEW_LIST_PATH));
        findViewById(R.id.btnSave).setOnClickListener(v -> {
            saveValues();
            Toast.makeText(this, "설정을 저장했습니다", Toast.LENGTH_SHORT).show();
            finish();
        });
        findViewById(R.id.btnLogin).setOnClickListener(v -> login());
        findViewById(R.id.btnClearToken).setOnClickListener(v -> {
            editToken.setText("");
            config.saveToken("", "");
            textLoginStatus.setText("토큰을 삭제했습니다");
        });
    }

    private void loadValues() {
        editBaseUrl.setText(config.getBaseUrl());
        editToken.setText(config.getToken());
        editUsername.setText(config.getUsername());
        editListPath.setText(config.getListPath());
        editCreatePath.setText(config.getCreatePath());
        editTokenPath.setText(config.getTokenPath());
        spinnerScheme.setSelection("Token".equals(config.getAuthScheme()) ? 1 : 0);
        textLoginStatus.setText(config.hasToken()
                ? "토큰 저장됨" + (config.getUsername().isEmpty() ? "" : " (" + config.getUsername() + ")")
                : "토큰 없음: 로그인하거나 토큰을 붙여 넣으세요");
    }

    private void saveValues() {
        config.save(editBaseUrl.getText().toString(),
                (String) spinnerScheme.getSelectedItem(),
                editToken.getText().toString(),
                editListPath.getText().toString(),
                editCreatePath.getText().toString(),
                editTokenPath.getText().toString());
    }

    private void login() {
        String username = editUsername.getText().toString().trim();
        String password = editPassword.getText().toString();
        if (username.isEmpty() || password.isEmpty()) {
            textLoginStatus.setText("아이디와 비밀번호를 입력하세요");
            return;
        }
        saveValues(); // 입력한 서버 주소로 로그인
        textLoginStatus.setText("로그인 중...");
        ApiClient api = new ApiClient(config);
        executor.execute(() -> {
            String token = null, error = null;
            try {
                token = api.obtainToken(username, password);
            } catch (ApiClient.ApiException e) {
                error = e.code == 400 ? "아이디 또는 비밀번호가 틀렸습니다" : "로그인 실패: " + e.getMessage();
            } catch (Exception e) {
                error = "연결 실패: " + e.getMessage();
            }
            final String t = token, err = error;
            main.post(() -> {
                if (err != null) {
                    textLoginStatus.setText(err);
                    return;
                }
                config.saveToken(t, username);
                editToken.setText(t);
                editPassword.setText("");
                textLoginStatus.setText("로그인 성공: " + username + " (토큰 저장됨)");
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
