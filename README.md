# YOLO 침입 감지 포토 블로그 (Edge · Service · Client)

**황준하 · 모바일/웹서비스 프로젝트 · 2026-12-08 기준**

Edge(YOLOv5)가 웹캠에서 사람을 검출해 Service(Django)에 올리고, Client(Android)가 목록과 이미지를 받아 봅니다.
API 규격, 자유 기능 F1~F3 과 측정값, 과제 항목별 구현 위치는 [NOTES.md](NOTES.md) 에 있습니다.

| 폴더 | 내용 |
|---|---|
| `Service_System/` | Service System — Django 5.2 + DRF 포토 블로그, REST API |
| `Edge_System/` | Edge System — YOLOv5 + Change Detection (`Edge_System/yolov5/changedetection.py`) |

<br>

## 실행

Python 3.10~3.13. 아래는 `uv` 기준이며 `python -m venv` + `pip` 로도 같습니다.

```bash
# Service
cd Service_System
uv venv .venv && VIRTUAL_ENV=.venv uv pip install -r requirements-dev.txt
.venv/bin/python manage.py migrate
.venv/bin/python manage.py createsuperuser
.venv/bin/python manage.py drf_create_token <username>
.venv/bin/python manage.py runserver 0.0.0.0:8000
.venv/bin/python manage.py test blog

# Edge
cd Edge_System
uv venv .venv && VIRTUAL_ENV=.venv uv pip install -r requirements.txt
.venv/bin/python -m unittest discover -s tests
cd yolov5
../.venv/bin/python detect.py --weights yolov5s.pt --source 0          # 웹캠, 또는 --source <동영상 파일>
```

<br>

## 환경변수 (이름만, 값은 저장소에 두지 않음)

| 시스템 | 이름 |
|---|---|
| Service | `DJANGO_SECRET_KEY`, `DJANGO_DEBUG`, `DJANGO_ALLOWED_HOSTS`, `STUDENT_TAG` |
| Edge | `EDGE_API_HOST`, `EDGE_API_TOKEN` (또는 `EDGE_API_USER`, `EDGE_API_PASSWORD`), `EDGE_DEVICE_NAME`, `EDGE_TARGET_CLASS`, `EDGE_CD_MODE`, `EDGE_ON_FRAMES`, `EDGE_OFF_SECONDS`, `EDGE_COOLDOWN_SECONDS`, `EDGE_OUTBOX`, `EDGE_OUTBOX_DIR`, `EDGE_RETRY_SECONDS`, `EDGE_CLOSE_WAIT_SECONDS`, `STUDENT_TAG` |
| API 검증 엔진 | `API_HOST`, `API_USER`, `API_PASSWORD` 또는 `API_TOKEN`, `STUDENT_TAG` |

서비스 주소: https://jun92.pythonanywhere.com
