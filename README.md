# YOLOv5 Edge 기반 침입 감지 포토블로그 — 게시 폭주 억제와 객체별 조회

**황준하 (2020104091) · 모바일/웹서비스프로젝트 FinalTerm · 2026-12-08 기준**

Edge(YOLOv5)가 웹캠에서 사람을 검출해 Service(Django, PythonAnywhere)에 올리고, Client(Android)가 목록과 이미지를 받아 봅니다.
API 규격, 자유 기능 F1~F3 과 측정값, 과제 항목별 구현 위치는 [NOTES.md](NOTES.md) 에 있습니다.

- 서비스 URL: https://jun92.pythonanywhere.com (조회용 계정은 [url.txt](url.txt))
- 보고서: `FinalTerm 보고서.pptx`

| 폴더 | 내용 |
|---|---|
| `Edge_System/` | Edge System — YOLOv5s + Change Detection (`Edge_System/yolov5/changedetection.py`), 단위 테스트 `Edge_System/tests/` |
| `Service_System/` | Service System — Django 5.2 + DRF 포토 블로그, REST API (`/api_root/Post/`, `/api/images/`) |
| `Client_System/` | Client System — Android(Java) PhotoViewer 앱, 설명은 [Client_System/README.md](Client_System/README.md) |
| `url.txt` | 서비스 URL, 소스코드 git 주소, 조회용 계정 |

<br>

## 실행

### Service_System (Python 3.10~3.13)

```bash
cd Service_System
python -m venv .venv && .venv/bin/pip install -r requirements-dev.txt     # 또는 uv venv + uv pip install
.venv/bin/python manage.py migrate
.venv/bin/python manage.py createsuperuser
.venv/bin/python manage.py drf_create_token <username>
.venv/bin/python manage.py runserver 0.0.0.0:8000
.venv/bin/python manage.py test blog                                     # API 자동 테스트
```

### Edge_System (Python 3.10~3.13)

```bash
cd Edge_System
python -m venv .venv && .venv/bin/pip install -r requirements.txt
.venv/bin/python -m unittest discover -s tests                            # ChangeDetection 테스트
cd yolov5
export EDGE_API_HOST=https://jun92.pythonanywhere.com EDGE_API_TOKEN=<token>
../.venv/bin/python detect.py --weights yolov5s.pt --source 0             # 웹캠 (기본: person, F1 stable, F3 outbox)
../.venv/bin/python detect.py --weights yolov5s.pt --source 0 --cd-mode lecture --target-class all --no-outbox --duration 75   # ch08 기본 규칙(비교용)
```

`yolov5s.pt` 는 첫 실행 때 자동으로 내려받습니다(저장소에는 넣지 않음).

### Client_System (Android, JDK 17+, compileSdk 35, minSdk 26)

```bash
cd Client_System
export ANDROID_HOME=<android-sdk 경로>
./gradlew assembleDebug
adb install -r app/build/outputs/apk/debug/app-debug.apk
adb shell am start -n com.example.photoviewer/.MainActivity
```

앱 오른쪽 위 설정(렌치) → 서버 주소 선택 → 아이디/비밀번호로 로그인하면 토큰을 받아 저장합니다.

<br>

## 환경변수 (이름만, 값은 저장소에 두지 않음)

| 시스템 | 이름 |
|---|---|
| Service | `DJANGO_SECRET_KEY`, `DJANGO_DEBUG`, `DJANGO_ALLOWED_HOSTS`, `STUDENT_TAG` |
| Edge | `EDGE_API_HOST`, `EDGE_API_TOKEN` (또는 `EDGE_API_USER`, `EDGE_API_PASSWORD`), `EDGE_DEVICE_NAME`, `EDGE_TARGET_CLASS`, `EDGE_CD_MODE`, `EDGE_ON_FRAMES`, `EDGE_OFF_SECONDS`, `EDGE_COOLDOWN_SECONDS`, `EDGE_OUTBOX`, `EDGE_OUTBOX_DIR`, `EDGE_RETRY_SECONDS`, `EDGE_CLOSE_WAIT_SECONDS`, `STUDENT_TAG` |
| API 검증 엔진 (`Service_System/tools/api_test_engine.py`) | `API_HOST`, `API_USER`, `API_PASSWORD` 또는 `API_TOKEN`, `STUDENT_TAG` |
| Client (`Client_System/local.properties`, 커밋 안 함) | `sdk.dir`, `photoblog.baseUrl`, `photoblog.authScheme`, `photoblog.token`(선택) |
