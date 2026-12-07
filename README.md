# PhotoViewer (Android client)

Photo Blog 서버(Django REST API)의 게시물·이미지를 동기화해서 보여 주고, 앱에서 새 게시물을 올리는 Android 네이티브(Java) 앱이에요.
강의 자료 ch05 의 `MainActivity` / `ImageAdapter` / `CloadImage` / `PutPost` 구조를 그대로 따르고, 그 위에 업로드 화면과 FinalTerm 신규 이미지 API 를 붙였어요.

## 화면과 클래스

| 화면 | 클래스 | 하는 일 |
|---|---|---|
| 메인 (시작·동기화) | `MainActivity`, `CloadImage`, `ImageAdapter` | [동기화] → 목록 API 호출 → 이미지 다운로드 → RecyclerView |
| 새 게시물 작성 | `UploadActivity`, `PutPost` | 제목·내용·게시 여부 입력, 갤러리 선택 또는 카메라 촬영 → multipart POST |
| 게시물 상세 | `PostDetailActivity` | 원본 이미지 다시 받기 + 작성자·작성일·검출 정보 |
| 검출 객체별 필터·통계 (F2) | `FilterActivity`, `StatsView`, `ImageFilter`, `ImageStats` | `/api/images/stats/` 요약(전체·오늘·객체별), 객체 칩·기간·최소 개수 → `/api/images/?label=...` 서버 필터 |
| 서버 설정 | `SettingsActivity`, `ApiConfig` | 서버 주소, 로그인(토큰 발급), 인증 방식, API 경로 |
| (API 계층) | `ApiClient`, `Post` | 목록·이미지·업로드·토큰 발급 HTTP 호출 |

## 앱이 쓰는 REST API

| 메서드 | 경로 (설정에서 변경 가능) | 용도 | 인증 |
|---|---|---|---|
| GET | `/api_root/Post/` | ch05 목록 (JSON 배열) | 선택 |
| GET | `/api/images/` | FinalTerm 신규 목록 (기본값). `page_size=20`, 최대 5쪽(100건). 필터 `label`, `date_from`, `date_to`, `min_count` | 필요 |
| GET | `/api/images/stats/` | F2 통계 `{total, latest_id, by_label[], by_day[]}`, 목록과 같은 필터 | 필요 |
| GET | `/api/images/<id>/image/` | 상세 화면 이미지 획득 (`image_file_url`) | 필요 |
| POST | `/api_root/Post/` | 업로드: `title`, `text`, `created_date`, `published_date`(선택), `image` | 필요 |
| POST | `/api-token-auth/` | `username`/`password` → `{"token": ...}` | 불필요 |

인증 헤더는 `Authorization: JWT <token>` 이에요. 설정에서 `Token` 으로 바꿀 수 있어요 (ch05 강의 코드 방식).
응답의 `label`, `count`, `confidence`, `source`(Edge 검출 정보)가 있으면 목록 카드와 상세 화면에 보여 줘요.

## 서버 주소와 토큰 설정

토큰은 코드에 넣지 않아요. 두 가지 방법 중 하나를 써요.

기본값은 `https://jun92.pythonanywhere.com` + `JWT` + `/api/images/` 예요. 처음 실행하면 로그인부터 해야 목록이 보여요.

1. **앱에서 설정 (권장)**: 메인 화면 오른쪽 위 렌치 아이콘 → 서버 주소 선택(`로컬 (에뮬레이터)` = `http://10.0.2.2:8000`, `PythonAnywhere` = `https://jun92.pythonanywhere.com`) → 아이디/비밀번호로 **로그인** → **저장**. 목록 API 는 `ch05 목록 API` / `신규 이미지 API` 버튼으로 바꿔요.
2. **빌드 기본값**: 저장소에 올라가지 않는 `local.properties` 에 적어요.

```properties
sdk.dir=/path/to/android-sdk
photoblog.baseUrl=https://jun92.pythonanywhere.com
# 로컬 서버: photoblog.baseUrl=http://10.0.2.2:8000
photoblog.authScheme=JWT
# photoblog.token=...   (선택, 로컬 테스트용. 커밋 금지)
```

## 빌드와 실행

```bash
export JAVA_HOME=/opt/homebrew/opt/openjdk@21
export ANDROID_HOME=/opt/homebrew/share/android-commandlinetools
./gradlew assembleDebug
adb install -r app/build/outputs/apk/debug/app-debug.apk
adb shell am start -n com.example.photoviewer/.MainActivity
```

요구 환경: JDK 17 이상, compileSdk 35, minSdk 26. AGP 8.7.3 + Gradle 8.11.1 (wrapper 포함).

## FinalTerm 자유 기능 F2 (Client 부분): 검출 객체별 필터·통계

게시물이 수백 건 쌓이면 원하는 객체(예: person)를 찾으려고 목록 전체와 이미지를 다 받아야 했어요.
F2 화면에서는 통계로 객체별 건수를 먼저 보고, 조건을 고르면 서버가 거른 목록만 받아요.

- 새로 작성한 파일: `FilterActivity.java`, `StatsView.java`, `ImageFilter.java`, `ImageStats.java`, `res/layout/activity_filter.xml`, `res/drawable/bg_filter_bar.xml`
- 바꾼 파일: `MainActivity.java` (필터 메뉴·필터 막대, 필터 쿼리로 목록 요청), `ApiClient.java` (`fetchStats`, `fetchPosts(filterQuery)`), `ApiConfig.java` (`statsUrl`, `isNewApi`)
- 조건을 바꿀 때마다 같은 조건의 `stats` 를 불러 "조건에 맞는 게시물 N건" 을 미리 보여 줘요.
- 한계: 필터는 신규 API(`/api/images/`)에서만 동작해요. 사람이 웹에서 쓴 글은 label 이 비어 객체 필터에 걸리지 않아요.

## 공통평가 01 편의 기능

1. 로그인으로 토큰 발급 (`/api-token-auth/`) — 토큰을 코드에 넣지 않음
2. 서버 주소·인증 방식·API 경로 설정 (로컬 ↔ PythonAnywhere 전환)
3. 당겨서 새로고침 + 업로드 후 자동 동기화, 최신순 정렬
4. 제목·본문·작성자·검출 객체 검색
5. 게시물 상세 보기 (원본 이미지, 작성/게시일, 검출 정보) + 지난 동기화 이후 새 게시물 `NEW` 표시

## 스크린샷 (`docs/screenshots/`)

| 파일 | 내용 |
|---|---|
| `01_client_start.png` | Client 시작 화면 |
| `02_client_sync_done.png` | Client 동기화 완료 화면 (ch05 `/api_root/Post/`) |
| `03_upload_compose.png` | 새 게시물 작성 (갤러리 이미지 선택) |
| `04_upload_done_list.png` | 업로드 후 자동 동기화, NEW 표시 |
| `05_final_new_api_list.png` | 신규 이미지 API(`/api/images/`) 목록 |
| `06_post_detail.png` | 상세 화면 (`/api/images/<id>/image/` 로 이미지 획득) |
| `07_search_filter.png` | 검색 |
| `08_upload_camera_compose.png`, `09_upload_camera_done.png` | 카메라 촬영 업로드 |
| `10_settings_login.png` | 서버 설정·로그인 |
| `11_f2_filter_stats.png` | F2 통계 요약 + 객체 칩 |
| `12_f2_filter_selected.png` | F2 조건 선택 (person·bird, 기간, 2개 이상) → 미리보기 19건 |
| `13_f2_filtered_list.png` | F2 서버 필터 결과 목록 (19건) |
| `14_f2_before_unfiltered.png` | F2 적용 전: 서버 505건 중 최신 100건을 이미지까지 모두 받음 |
| `21_cloud_f2_filter_stats.png` | 클라우드(`https://jun92.pythonanywhere.com`) F2 통계 화면 |
| `22_cloud_f2_filter_selected.png` | 클라우드 F2 조건 선택 |
| `23_cloud_f2_filtered_list.png` | 클라우드 F2 필터 결과 목록 |

01~10 은 로컬 테스트 서버 복사본(`http://10.0.2.2:8001`), 11~14 는 로컬 서버(`http://10.0.2.2:8000`), 21~23 은 클라우드 서버(조회용 계정)로 찍었어요.
