# Edge가 검출하고, Service가 저장·제공하고, Client가 골라 본다

**Service(Django) + Edge(YOLOv5) 개발 노트 · 공통평가01·02, FinalTerm 공용 · 2026-12-08 기준**

이 문서는 세 과제가 함께 쓰는 서버·Edge 코드의 구조, API 규격, 실행 방법, 자유 기능(F1~F3)과 측정값, 그리고 과제 항목별 구현 위치를 한곳에 모은 것입니다.
측정값은 모두 개발용 동영상(OpenCV 샘플 `vtest.avi`, 768x576, 10fps, 79.5초)으로 낸 값입니다.
FinalTerm 보고서는 "본인이 만든 입력(웹캠)"을 요구하므로, 보고서에 넣을 수치는 같은 명령을 웹캠으로 다시 돌려 얻어야 합니다(§7).

> [!IMPORTANT]
> **`/api_root/Post/` 는 ch05 앱과 ch08 Edge 가 쓰는 그대로 둔다.** 새 기능은 필드 추가(`id`, `label` 등)와 새 경로(`/api/...`)로만 넣었다. 그래서 강의 코드 그대로의 앱·Edge 도 지금 서버에서 동작한다.

**바로 가기** &nbsp; [구조](#1-구조) · [API](#2-api) · [환경변수](#3-환경변수) · [실행](#4-실행) · [F1~F3](#5-자유-기능-f1f3) · [항목 매핑](#6-과제-항목--구현-위치) · [증빙 목록](#7-라이브-실행으로만-얻는-증빙)

<br>

## 1. 구조

```
[Edge: Edge_System/yolov5]                  [Service: Service_System/ (Django)]         [Client: Android]
 웹캠(0) / 동영상 파일                        PORT 8000 (로컬) / 443 (PythonAnywhere)
 detect.py ─ YOLOv5s(COCO 80) ─┐
 changedetection.py            │  HTTP POST multipart  ┌─ /api_root/Post/  (ch05·ch08 호환)
   add(): 1-3 한 종류 추적      ├──────────────────────▶│  /api-token-auth/ (토큰 발급)
   F1 stable 규칙               │  Authorization: JWT   │  /api/images/...  ◀──── GET (Token) ──── 목록·필터·이미지
   F3 outbox 재전송             │                       │  /admin/, /accounts/login/, /
                               └ outbox/*.json (실패분)  └─ SQLite + media/blog_image/
```

| 폴더 | 다른 과제 제출 시 이름 | 내용 |
|---|---|---|
| `Service_System/` | `PhotoBlogServer/`(공통01·02) | Django 5.2 + DRF |
| `Edge_System/yolov5/` | `YOLOv5/`(공통02) | ultralytics/yolov5 @2e701cb + `changedetection.py` + `detect.py` 수정 |
| `Edge_System/tests/` | Edge 폴더 안 | ChangeDetection 단위 테스트 |
| `Client_System/` | (FinalTerm 만) | Android PhotoViewer (Java), git subtree 로 이력째 병합 |

커밋 순서: lab03 복사 → yolov5 원본(수정 없음) → Service 기능별 → Edge 기본 → F1 → F3 → 테스트. 외부 원본 코드 커밋이 분리되어 있습니다.

<br>

## 2. API

인증: `Authorization: Token <key>` 와 `Authorization: JWT <key>` 둘 다 받습니다 (`Service_System/blog/authentication.py`). 브라우저에서는 `/accounts/login/` 또는 `/admin/` 로그인 세션으로도 됩니다.

| 메서드 | 경로 | 인증 | 파라미터 | 응답 |
|---|---|---|---|---|
| POST | `/api-token-auth/` | 없음 | form: `username`, `password` | `200 {"token": "<40자>"}` / 틀리면 `400` |
| GET | `/api/me/` | 필수 | - | `{"id", "username", "is_staff"}` / `401` |
| GET | `/api_root/Post/` | 없음 | - | **JSON 배열**(페이지 없음, 최신순) of Post |
| POST | `/api_root/Post/` | 필수 | multipart: `title`*, `text`*, `image`(파일), `created_date`, `published_date`, `author`, `label`, `count`, `confidence`, `source` | `201` Post / `400 {"필드": [오류]}` / `401` |
| GET·PUT·PATCH·DELETE | `/api_root/Post/<id>/` | 조회 없음, 변경 필수 | - | Post / `204` |
| GET | `/api/images/` | 필수 | `page`, `page_size`(≤100, 기본 10), `ordering`(`-created_date`기본·`created_date`·`-id`·`id`), 필터: `label`(콤마로 여러 개), `q`(제목·본문 포함), `date_from`·`date_to`(YYYY-MM-DD, 서울 시간), `min_count`, `since_id`(이 id 보다 큰 것), `source` | `{"count", "next", "previous", "results": [Image]}` / 잘못된 값 `400` / 없는 페이지 `404` |
| GET | `/api/images/<id>/` | 필수 | - | Image / `404` |
| GET | `/api/images/<id>/image/` | 필수 | - | 이미지 바이트 (`Content-Type: image/jpeg` 등) / 파일 없음 `404` |
| GET | `/api/images/stats/` | 필수 | 목록과 같은 필터 | `{"total", "latest_id", "latest_created_date", "by_label": [{"label","count"}], "by_day": [{"date","count"}] (최근 14일)}` |

Post (`/api_root/Post/`): `id, author(사용자 pk), title, text, created_date, published_date, image(절대 URL), label, count, confidence, source`

Image (`/api/images/`): `id, author(사용자 이름), title, text, created_date, published_date, image(절대 URL, /media/ 공개), image_file_url(/api/images/<id>/image/, 토큰 필요), label, count, confidence, source`

예시 (`GET /api/images/?label=person&page_size=1`):

```json
{"count": 51, "next": "http://127.0.0.1:8000/api/images/?label=person&page=2&page_size=1", "previous": null,
 "results": [{"id": 182, "author": "admin", "title": "person x8 #4091",
   "text": "person, count=8, conf=0.87, reason=more, device=vtest-stable-person2",
   "created_date": "2026-12-08T01:33:40.792407+09:00", "published_date": "2026-12-08T01:33:40.792407+09:00",
   "image": "http://127.0.0.1:8000/media/blog_image/2026/12/08/1-33-40-792407.jpg",
   "image_file_url": "http://127.0.0.1:8000/api/images/182/image/",
   "label": "person", "count": 8, "confidence": 0.8738, "source": "vtest-stable-person2"}]}
```

앱이 새 게시물만 받으려면 마지막으로 본 id 를 기억했다가 `GET /api/images/?since_id=<id>` 를 부르면 됩니다.
웹 화면: `/`(목록), `/post/<id>/`, `/post/new/`, `/post/<id>/edit/`, `/accounts/login/`, `/admin/`(라벨·출처·날짜 필터, 썸네일).

<br>

## 3. 환경변수

값은 저장소에 없습니다. 이름만 적습니다.

| 이름 | 쓰는 곳 | 용도 | 기본값 |
|---|---|---|---|
| `DJANGO_SECRET_KEY` | Service | 운영 SECRET_KEY | 개발용 임시 키 |
| `DJANGO_DEBUG` | Service | `False` 면 운영 모드 | `True` |
| `DJANGO_ALLOWED_HOSTS` | Service | 추가 호스트(콤마) | 없음 |
| `STUDENT_TAG` | Service 테스트·Edge·검증 엔진 | 제목에 넣는 학번 뒤 4자리 | `4091` |
| `EDGE_API_HOST` | Edge | 서버 주소 | `http://127.0.0.1:8000` |
| `EDGE_API_TOKEN` | Edge | 보안키(토큰). 없으면 아래 두 값으로 발급 | 없음 |
| `EDGE_API_USER`, `EDGE_API_PASSWORD` | Edge | 토큰 발급용 계정 | 없음 |
| `EDGE_DEVICE_NAME` | Edge | 게시물 `source` 값 | `edge-01` |
| `EDGE_TARGET_CLASS` | Edge | 1-3 추적할 COCO 클래스, `all` 이면 80개 전체 | `person` |
| `EDGE_CD_MODE` | Edge | `lecture`(ch08 규칙) / `stable`(F1) | `stable` |
| `EDGE_ON_FRAMES` | Edge F1 | 나타남 확정에 필요한 연속 프레임 | `3` |
| `EDGE_OFF_SECONDS` | Edge F1 | 사라짐 확정에 필요한 시간 | `3.0` |
| `EDGE_COOLDOWN_SECONDS` | Edge F1 | 게시 사이 최소 간격 | `10.0` |
| `EDGE_OUTBOX` | Edge F3 | `0` 이면 끔 | `1` |
| `EDGE_OUTBOX_DIR` | Edge F3 | 실패분 저장 폴더 | `./outbox` |
| `EDGE_RETRY_SECONDS` | Edge F3 | 재전송 간격 | `5.0` |
| `EDGE_CLOSE_WAIT_SECONDS` | Edge F3 | 종료 전 재전송 대기 최대 시간 | `30.0` |
| `API_HOST`, `API_USER`, `API_PASSWORD`(또는 `API_TOKEN`) | 검증 엔진 | `tools/api_test_engine.py` 대상 서버 | `http://127.0.0.1:8000` |

<br>

## 4. 실행

Service:

```bash
cd Service_System
uv venv --python 3.12 .venv && VIRTUAL_ENV=.venv uv pip install -r requirements-dev.txt   # 또는 python -m venv + pip
.venv/bin/python manage.py migrate
.venv/bin/python manage.py createsuperuser
.venv/bin/python manage.py drf_create_token <user>
.venv/bin/python manage.py runserver 0.0.0.0:8000
.venv/bin/python manage.py test blog                                    # 41 tests OK
.venv/bin/coverage run manage.py test blog && .venv/bin/coverage html    # 98%, htmlcov/index.html
API_HOST=http://127.0.0.1:8000 API_USER=<user> API_PASSWORD=<pw> .venv/bin/python tools/api_test_engine.py -v   # 8 tests OK
.venv/bin/python tools/socket_server.py --port 8000 --out request.txt  # 공통01 ID7 (Django 를 끄고 실행)
```

Edge (Apple Silicon 은 `--device mps`, 그 외 `--device cpu`):

```bash
cd Edge_System
uv venv --python 3.12 .venv && VIRTUAL_ENV=.venv uv pip install -r requirements.txt
.venv/bin/python -m unittest discover -s tests -v                       # 13 tests OK
cd yolov5
export EDGE_API_HOST=http://127.0.0.1:8000 EDGE_API_TOKEN=<token> STUDENT_TAG=4091
../.venv/bin/python detect.py --weights yolov5s.pt --source 0             # 웹캠 (기본: person, F1, F3)
../.venv/bin/python detect.py --weights yolov5s.pt --source clip.mp4      # 동영상 파일
# 측정용 옵션
#   --cd-mode lecture --target-class all --no-outbox   : ch08 기본 시스템과 같은 규칙
#   --duration 75                                      : 75초 뒤 종료하고 요약 출력
#   --nosave                                           : 결과 동영상 저장 생략
```

종료 시 `[CD] summary ... sent=.. suppressed=.. queued=.. resent=.. posts_per_min=..` 한 줄이 나옵니다.
프레임별 이벤트는 `runs/detect/<name>/edge_events.csv`, 게시한 이미지는 `runs/detect/<name>/detected/Y/M/D/` 에 남습니다.

<br>

## 5. 자유 기능 F1~F3

공통01·02나 강의 코드에 있던 기능은 넣지 않았습니다. 한 기능은 한 문제만 풉니다.

| F | 이름 | 해결하는 문제 | 시스템 | 새로 쓴 코드 |
|---|---|---|---|---|
| F1 | 게시 폭주 억제 | ch08 규칙은 검출이 한 프레임만 끊겨도 새 게시물을 만든다 | Edge | `changedetection.py` `_add_stable()` |
| F2 | 객체별 검색·통계 | 게시물이 쌓이면 원하는 객체 이벤트를 찾으려 전체를 내려받아야 한다 | Edge(메타데이터 전송) + Service(필터·통계) + Client(필터 UI, Android 담당) | `api.py` `filter_posts()`, `ImageViewSet.stats()`, `models.py` label/count/confidence/source |
| F3 | 전송 실패 보관·재전송 | 서버가 잠깐 끊기면 ch08 Edge 는 예외로 멈추고 이후 검출을 모두 잃는다 | Edge | `changedetection.py` `send()` except 절, `_enqueue()`, `flush_outbox()`, `close()` |

Client 쪽에 별도의 새 문제(예: 새 게시물 알림)를 F 로 내고 싶다면 F2 와 F3 중 하나를 빼야 합니다(최대 3개). 서버는 이미 `since_id` 로 그 기능을 받쳐 줍니다.

### F1 게시 폭주 억제

- **규칙** (`changedetection.py` `_add_stable()`)
  - 나타남: 대상 클래스가 연속 `EDGE_ON_FRAMES`(3)프레임 보여야 확정
  - 사라짐: `EDGE_OFF_SECONDS`(3초) 동안 계속 안 보여야 확정. 그 전에 다시 보이면 같은 방문으로 본다
  - 개수 증가: 확정된 개수가 마지막 게시 개수보다 커지면(예: 1명 → 2명) 이벤트
  - 최소 간격: 게시 사이 `EDGE_COOLDOWN_SECONDS`(10초). 그 안의 이벤트는 `suppressed` 로 기록만 함
- **설계 이유**: 3프레임은 30fps 웹캠에서 0.1초라 실제 출현은 거의 늦추지 않고 1~2프레임 오검출은 거른다. 3초 사라짐은 고개 돌림·잠깐 가림을 같은 방문으로 묶는다. 간격만 두는 방식(버린 대안 1)은 깜빡임을 그대로 두고 수만 줄여 실제 재출현을 놓친다. IoU 추적(버린 대안 2)은 "같은 종류는 같은 객체"라는 과제 1-3 전제와 맞지 않고 연산이 늘어난다.
- **측정** (vtest.avi 79.5초, 같은 입력)

| 설정 | 게시물 | 분당 |
|---|---|---|
| ch08 기본 시스템 그대로 (`--cd-mode lecture --target-class all`) | **111건** | 83.8 |
| 1-3 만 적용 (`lecture`, person) | 1건 (계속 사람이 있어 새로 온 사람을 전혀 못 올림) | 0.8 |
| F1 적용 (`stable`, person) | **4건** (이벤트 21건 중 17건 간격 억제) | 3.0 |

  화면 4분할 잘라 낸 영상(사람이 드나듦)에서 `lecture` person → `stable` person: 11 → 4, 6 → 5, 8 → 4, 1 → 3건.
- **정상·예외 사례** (`Edge_System/tests/test_changedetection.py`): 1프레임 깜빡임 20프레임 → lecture 10건, stable 1건 / 2프레임 오검출(임계 미만) → 0건 / 4초 떠났다 다시 옴 → 2건 / 쿨다운 중 인원 증가 → 억제 후 쿨다운 뒤 게시.
- **한계**: 같은 종류를 하나로 보므로 한 사람이 나가고 다른 사람이 3초 안에 들어오면 한 방문으로 묶인다. 쿨다운 10초 안의 두 번째 사건은 게시되지 않는다(로그에는 남음).

### F2 객체별 검색·통계

- **문제**: ch05 앱의 동기화는 `/api_root/Post/` 전체를 받는다. 개발 DB(505건) 기준 JSON 194,976 B + 이미지 505장(평균 34.6 KB, 합계 약 17.6 MB). 이 중 person 은 51건뿐이다. 제목 문자열만으로는 객체·개수·장치로 거를 수 없다.
- **구현**: Edge 가 `label, count, confidence, source` 를 함께 올리고(`send()`), Service 가 `filter_posts()` 로 거르고 `stats()` 로 요약한다. 관리자 화면에도 라벨·출처 필터.
- **측정**: `GET /api/images/?label=person` 첫 페이지 = 10건, 4,585 B (+이미지 10장 약 0.35 MB). `GET /api/images/stats/` = 539 B 로 라벨별 건수 확인.
- **예외**: `date_from=2026-13-01`, `min_count=-1`, `since_id=abc`, `ordering=title` → 400. 없는 라벨 → 빈 목록.
- **한계**: 사람이 웹에서 직접 쓴 글은 label 이 비어 라벨 필터에 걸리지 않는다(`q` 로는 찾음).

### F3 전송 실패 보관·재전송

- **문제**: ch08 `send()` 는 `requests.post` 예외를 처리하지 않는다. 서버가 끊기면 `ConnectionError` 로 detect.py 전체가 종료된다. 개발 중 서버 자동 재시작(settings 수정) 순간에 실제로 이렇게 멈췄다(문제 해결 기록 후보).
- **구현**: 연결 오류·시간 초과·5xx 면 320x240 이미지 경로와 게시 데이터를 `outbox/<ns>.json` 으로 저장하고, 매 프레임 `add()` 에서 `EDGE_RETRY_SECONDS` 마다 오래된 순서로 재전송한다. 4xx 는 다시 보내도 실패하므로 `outbox/failed/` 로 옮긴다. 시작할 때 지난 실행의 남은 건부터 보내고, 종료 전에는 최대 30초 재시도한다.
- **측정** (vtest.avi, lecture·all 규칙으로 게시를 많이 만들고 실행 15초 뒤 서버를 20초 동안 끔)

| 설정 | 서버에 도착한 게시물 | Edge 상태 |
|---|---|---|
| F3 없음 (`--no-outbox`, ch08 그대로) | 111건 중 **35건** (영상 35.5초에서 종료) | `ConnectionError` 로 종료 |
| F3 적용 | 111건 중 **111건** (33건 즉시 + 78건 보관 후 재전송, 남은 0건) | 끝까지 실행 |

- **설계 이유**: 메모리 큐(버린 대안)는 프로세스가 죽으면 사라진다. 파일 하나에 한 건이라 부분 실패에도 나머지는 안전하다. 별도 스레드 대신 프레임 루프 안에서 간격을 두고 재시도해 구조를 단순하게 했다.
- **한계**: 재전송 게시물의 `created_date` 는 검출 시각 그대로라 목록에서는 제자리에 들어가지만, `since_id` 로 새 글을 받는 앱에는 늦게 나타난다. 디스크 용량 제한은 없다.

<br>

## 6. 과제 항목 → 구현 위치

경로는 이 저장소(FinalTerm 제출 형식) 기준입니다. 공통01·02 제출본에서는 `Service_System/` → `PhotoBlogServer/`, `Edge_System/yolov5/` → `YOLOv5/` 로 바꿔 적습니다.

### 공통평가 01

| ID | 항목 | 구현·증빙 위치 |
|---|---|---|
| 1 | 폴더 구조 | 최종 저장소 루트 (오케스트레이터 조립) |
| 2 | GitHub push | 오케스트레이터 |
| 3 | 포토 블로그 API (POST) | `Service_System/blog/views.py` `blogImage`, `serializers.py` `PostSerializer`, 웹 작성 `views.post_new` |
| 4 | API 검증(2/3) telnet | `GET /api_root/Post/` (`Authorization: Token ...` 도 받음 — `authentication.py`) |
| 5 | API 검증(3/3) codebeautify | 같은 응답 JSON 배열 |
| 6 | API 자동 테스트 + 커버리지 | `Service_System/blog/tests.py` (41개), `Service_System/tools/api_test_engine.py` (실서버 8개), `.coveragerc` → `htmlcov/index.html` (98%) |
| 7 | Socket Server 요청 메시지 | `Service_System/tools/socket_server.py` → `request.txt` |
| 8~10 | Server/Client 연동 | Service 로컬 실행 + Android |
| 11 | Upload (Post 에 따른 UI) | 서버는 `POST /api_root/Post/` multipart 를 받음 (Android 담당) |
| 12~13 | PythonAnywhere | `settings.py` ALLOWED_HOSTS·CSRF_TRUSTED_ORIGINS·STATIC_ROOT·MEDIA_ROOT·환경변수 |
| 14 | 편의 기능(최대 5) 후보 | 토큰 키워드 2종(`authentication.py`), 로그인 페이지(`registration/login.html`), 관리자 썸네일·필터(`admin.py`), 게시물 수정·삭제 API(`/api_root/Post/<id>/`), 라벨 배지(`post_list.html`) |

### 공통평가 02

| ID | 항목 | 구현·증빙 위치 |
|---|---|---|
| 3 | YOLOv5 설치·실행 | `Edge_System/yolov5` 원본 커밋 `외부 원본 코드` + `python detect.py --source 0` (수정 전 커밋 체크아웃으로 실행) |
| 4 | 검출기 코드 수정 | `Edge_System/yolov5/changedetection.py` `ChangeDetection.__init__/add/send`, `detect.py` `# added` 줄 (69~70, 183~184, 256~258, 271~273, 301~304, 334~337, 428~431) |
| 5 | 블로그 등록 결과 (api_root) | `http://127.0.0.1:8000/api_root/Post/` |
| 6 | 블로그 등록 결과 (목록·이미지) | `http://127.0.0.1:8000/` |
| 7 | 모바일 화면 | Android |
| 8~9 | PythonAnywhere | `https://jun92.pythonanywhere.com/api_root/Post/`, `/` |
| 10 | 편의 기능(최대 2) 후보 | 공통01 에서 쓰지 않은 것 중 선택. 단, FinalTerm F1~F3 와 겹치면 FinalTerm 에서 인정되지 않으니 F 와 다른 것을 고른다 |

### FinalTerm 조건대비표

| 행 | 구현 | 위치 |
|---|---|---|
| 1-1 YOLOv5 pretrained | O | `Edge_System/yolov5/detect.py` `run()` (`--weights yolov5s.pt`) |
| 1-2 COCO 80 클래스 | O | `detect.py` `names = model.names`, `--target-class all` 로 80개 전체 |
| 1-3 한 종류 객체 Change Detection | O | `changedetection.py` `ChangeDetection.__init__` (target_idx), `_add_lecture()` |
| 1-4 게시 REST API 사용 | O | `changedetection.py` `send()`, `_post()` (`POST /api_root/Post/`, `JWT` 토큰) |
| 1-5 자유 기능 | F1, F3 (F2 일부) | `_add_stable()`, `flush_outbox()` |
| 2-1 보안키 로그인 | O | `Service_System/blog/authentication.py` `JWTKeywordTokenAuthentication`, `mysite/urls.py` `/api-token-auth/`, `/accounts/login/` |
| 2-2 Image Blog·관리 | O | `Service_System/blog/views.py` `post_list/post_detail/post_new/post_edit`, `admin.py` `PostAdmin` |
| 2-3 게시 REST API 제공 | O | `views.py` `blogImage`, `serializers.py` `PostSerializer` |
| 2-4 이미지 목록·획득 API | O | `Service_System/blog/api.py` `ImageViewSet` (`list`, `retrieve`, `image()`), `ImagePagination` |
| 2-5 자유 기능 | F2 | `api.py` `filter_posts()`, `ImageViewSet.stats()` |
| 3-1~3-4 | O | `Client_System/app/src/main/java/com/example/photoviewer/` (`MainActivity`, `ApiClient`, `FilterActivity`) |

<br>

## 7. 라이브 실행으로만 얻는 증빙

웹캠·실기기·PythonAnywhere 가 필요해서 이 작업에서 만들지 못한 것들입니다.

- **F1 필요성 수치 (FinalTerm 7쪽)**: 웹캠으로 `--cd-mode lecture --target-class all --no-outbox --duration 75` 실행 → 요약 줄의 `sent` (예시 양식의 "75초 동안 58건"에 해당)
- **F1 적용 후 (14쪽)**: 같은 장면을 `--duration 75` (기본 stable·person)로 실행 → `sent`, `suppressed`
- **F3 전후 (14쪽)**: 웹캠 실행 중 서버(runserver)를 20초 끔 → `--no-outbox` 는 Traceback 종료 화면, 기본은 `[CD] 전송 실패 -> outbox 저장` 후 `resent` 와 `pending=0`
- **F2 전후**: 브라우저에서 `/api_root/Post/` 전체와 `/api/images/?label=person`, `/api/images/stats/` (주소창 포함)
- **단계 연결 (15쪽)**: 한 번의 웹캠 실행 → Edge 터미널의 `<Response [201]> person x1 #4091` → `https://jun92.pythonanywhere.com/` 같은 게시물 → 앱 목록 같은 게시물. Edge 는 `EDGE_API_HOST=https://jun92.pythonanywhere.com` 으로 실행
- **2-1·2-4 클라우드 화면**: PythonAnywhere 주소의 `/accounts/login/`, `/api/images/`, `/api/images/<id>/image/`, `/admin/blog/post/`
- **공통01**: telnet 화면(ID4), codebeautify(ID5), `htmlcov/index.html`(ID6), 소켓 서버 `request.txt` 를 VSCode 로 연 화면(ID7), PythonAnywhere 화면(ID12·13)
- **공통02**: 수정 전 `detect.py --source 0` 객체 인식 화면(ID3), VSCode 에서 `changedetection.py` 와 `detect.py` 수정 부분(ID4)
- **커밋 이력 (17쪽)**: `git log --date=short --format="%h %ad %s"`
- **문제 해결 기록 후보 (18쪽)**: 개발 서버 자동 재시작 순간 Edge 가 `requests.exceptions.ConnectionError` 로 멈춤 → 원인: ch08 `send()` 예외 처리 없음 → 해결: F3 → 확인: 같은 중단에서 111/111 도착
