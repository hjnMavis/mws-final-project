package com.example.photoviewer;

import android.graphics.Bitmap;
import android.graphics.ImageDecoder;
import android.net.Uri;
import android.os.AsyncTask;
import android.os.Bundle;
import android.view.View;
import android.widget.Button;
import android.widget.CheckBox;
import android.widget.EditText;
import android.widget.ImageView;
import android.widget.ProgressBar;
import android.widget.TextView;
import android.widget.Toast;

import androidx.activity.result.ActivityResultLauncher;
import androidx.activity.result.PickVisualMediaRequest;
import androidx.activity.result.contract.ActivityResultContracts;
import androidx.appcompat.app.AppCompatActivity;
import androidx.core.content.FileProvider;

import java.io.ByteArrayOutputStream;
import java.io.File;
import java.time.ZonedDateTime;
import java.time.format.DateTimeFormatter;
import java.util.LinkedHashMap;
import java.util.Map;

/**
 * 공통평가 01 - MainActivity Upload (Post 에 따른 UI 제공, 상).
 * Post 모델의 필드(title, text, created_date, published_date, image)를 화면에서 입력받아
 * PutPost(AsyncTask) 로 multipart/form-data POST 한다. 인증: Authorization: JWT <token>
 */
public class UploadActivity extends AppCompatActivity {

    EditText editTitle, editText;
    CheckBox checkPublish;
    ImageView imagePreview;
    TextView textStatus;
    ProgressBar progress;
    Button btnPost;

    ApiConfig config;
    Bitmap selectedBitmap;
    Uri cameraUri;
    PutPost taskUpload;

    // 갤러리(사진 선택기)에서 이미지 선택
    private final ActivityResultLauncher<PickVisualMediaRequest> pickImage =
            registerForActivityResult(new ActivityResultContracts.PickVisualMedia(), uri -> {
                if (uri != null) setImage(uri);
            });

    // 카메라로 촬영 (FileProvider 임시 파일)
    private final ActivityResultLauncher<Uri> takePicture =
            registerForActivityResult(new ActivityResultContracts.TakePicture(), ok -> {
                if (ok != null && ok && cameraUri != null) setImage(cameraUri);
            });

    @Override
    protected void onCreate(Bundle savedInstanceState) {
        super.onCreate(savedInstanceState);
        setContentView(R.layout.activity_upload);
        if (getSupportActionBar() != null) getSupportActionBar().setDisplayHomeAsUpEnabled(true);

        config = new ApiConfig(this);
        editTitle = findViewById(R.id.editTitle);
        editText = findViewById(R.id.editText);
        checkPublish = findViewById(R.id.checkPublish);
        imagePreview = findViewById(R.id.imagePreview);
        textStatus = findViewById(R.id.textStatus);
        progress = findViewById(R.id.progressUpload);
        btnPost = findViewById(R.id.btnPost);

        findViewById(R.id.btnGallery).setOnClickListener(v -> pickImage.launch(
                new PickVisualMediaRequest.Builder()
                        .setMediaType(ActivityResultContracts.PickVisualMedia.ImageOnly.INSTANCE)
                        .build()));
        findViewById(R.id.btnCamera).setOnClickListener(v -> launchCamera());
        btnPost.setOnClickListener(v -> onClickPost());

        textStatus.setText("업로드 서버: " + config.createUrl());
    }

    @Override
    public boolean onSupportNavigateUp() {
        finish();
        return true;
    }

    private void launchCamera() {
        try {
            File dir = new File(getCacheDir(), "camera");
            if (!dir.exists()) dir.mkdirs();
            File file = new File(dir, "capture_" + System.currentTimeMillis() + ".jpg");
            cameraUri = FileProvider.getUriForFile(this, getPackageName() + ".fileprovider", file);
            takePicture.launch(cameraUri);
        } catch (Exception e) {
            Toast.makeText(this, "카메라를 열 수 없습니다: " + e.getMessage(), Toast.LENGTH_LONG).show();
        }
    }

    private void setImage(Uri uri) {
        try {
            ImageDecoder.Source source = ImageDecoder.createSource(getContentResolver(), uri);
            // 업로드 용량을 줄이기 위해 긴 변을 1600px 이하로 줄인다
            selectedBitmap = ImageDecoder.decodeBitmap(source, (decoder, info, src) -> {
                int w = info.getSize().getWidth(), h = info.getSize().getHeight();
                int longest = Math.max(w, h);
                if (longest > 1600) {
                    float scale = 1600f / longest;
                    decoder.setTargetSize(Math.round(w * scale), Math.round(h * scale));
                }
                decoder.setAllocator(ImageDecoder.ALLOCATOR_SOFTWARE);
            });
            imagePreview.setImageBitmap(selectedBitmap);
            textStatus.setText("이미지 선택됨 (" + selectedBitmap.getWidth() + "x" + selectedBitmap.getHeight() + ")");
        } catch (Exception e) {
            Toast.makeText(this, "이미지를 불러올 수 없습니다: " + e.getMessage(), Toast.LENGTH_LONG).show();
        }
    }

    public void onClickPost() {
        String title = editTitle.getText().toString().trim();
        String text = editText.getText().toString().trim();
        if (title.isEmpty()) {
            editTitle.setError("제목을 입력하세요");
            return;
        }
        if (text.isEmpty()) {
            editText.setError("내용을 입력하세요");
            return;
        }
        if (selectedBitmap == null) {
            Toast.makeText(this, "이미지를 선택하거나 촬영하세요", Toast.LENGTH_SHORT).show();
            return;
        }
        if (taskUpload != null && taskUpload.getStatus() == AsyncTask.Status.RUNNING) return;

        String now = ZonedDateTime.now().withNano(0).format(DateTimeFormatter.ISO_OFFSET_DATE_TIME);
        Map<String, String> fields = new LinkedHashMap<>();
        fields.put("title", title);
        fields.put("text", text);
        fields.put("created_date", now);
        if (checkPublish.isChecked()) fields.put("published_date", now);

        taskUpload = new PutPost(fields, selectedBitmap);
        taskUpload.execute(config.createUrl());
    }

    // ---------------------------------------------------------------- 업로드 (강의 자료 19p PutPost)
    private class PutPost extends AsyncTask<String, Void, String> {
        private final Map<String, String> fields;
        private final Bitmap bitmap;
        private String error;

        PutPost(Map<String, String> fields, Bitmap bitmap) {
            this.fields = fields;
            this.bitmap = bitmap;
        }

        @Override
        protected void onPreExecute() {
            progress.setVisibility(View.VISIBLE);
            btnPost.setEnabled(false);
            textStatus.setText("업로드 중...");
        }

        @Override
        protected String doInBackground(String... urls) {
            try {
                ByteArrayOutputStream bos = new ByteArrayOutputStream();
                bitmap.compress(Bitmap.CompressFormat.JPEG, 90, bos);
                String fileName = "photoviewer_" + System.currentTimeMillis() + ".jpg";
                return new ApiClient(config).createPost(fields, bos.toByteArray(), fileName, "image/jpeg");
            } catch (ApiClient.ApiException e) {
                error = (e.code == 401 || e.code == 403)
                        ? "인증 실패 (" + e.code + "): 설정에서 토큰을 확인하세요"
                        : "업로드 실패: " + e.getMessage();
            } catch (Exception e) {
                e.printStackTrace();
                error = "연결 실패: " + e.getMessage();
            }
            return null;
        }

        @Override
        protected void onPostExecute(String response) {
            progress.setVisibility(View.GONE);
            btnPost.setEnabled(true);
            if (error != null) {
                textStatus.setText(error);
                Toast.makeText(UploadActivity.this, error, Toast.LENGTH_LONG).show();
                return;
            }
            Toast.makeText(UploadActivity.this, "Upload 완료: " + fields.get("title"), Toast.LENGTH_LONG).show();
            setResult(RESULT_OK);
            finish();
        }
    }
}
