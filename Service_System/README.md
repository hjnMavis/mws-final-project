# Photo Blog Server (Django)

**모바일/웹서비스 프로젝트 · 황준하 · Service System · 2026-12-08 기준**

이미지 블로그와 REST API 를 제공하는 Django 서버입니다.
Edge(YOLOv5)가 검출 이미지를 올리고, Android 앱이 목록과 이미지를 받아 갑니다.
실습과제03(이미지 블로그) 코드에서 출발해 ch05(모바일 포토 블로그)와 ch08(YOLO 침입자 감시), FinalTerm 의 이미지 목록·획득 API 를 더했습니다.

<br>

## 실행

```bash
python3 -m venv .venv && source .venv/bin/activate      # Python 3.10 ~ 3.13
pip install -r requirements-dev.txt                     # 운영은 requirements.txt 만
python manage.py migrate
python manage.py createsuperuser
python manage.py drf_create_token <username>            # Edge·앱에서 쓸 보안키(토큰)
python manage.py runserver 0.0.0.0:8000
```

테스트와 커버리지:

```bash
python manage.py test blog                              # 41개
coverage run manage.py test blog && coverage report && coverage html   # htmlcov/index.html
```

실행 중인 서버를 네트워크 너머로 검증하는 엔진:

```bash
API_HOST=http://127.0.0.1:8000 API_USER=<user> API_PASSWORD=<pw> STUDENT_TAG=4091 python tools/api_test_engine.py -v
```

<br>

## 환경변수 (값은 저장소에 두지 않음)

| 이름 | 용도 | 기본값 |
|---|---|---|
| `DJANGO_SECRET_KEY` | 운영 SECRET_KEY | 개발용 임시 키 |
| `DJANGO_DEBUG` | `False` 로 운영 모드 | `True` |
| `DJANGO_ALLOWED_HOSTS` | 추가 호스트(콤마 구분, 예: 실기기 테스트용 PC IP) | 없음 |
| `STUDENT_TAG` | 테스트 데이터 제목에 넣는 학번 뒤 4자리 | `4091` |

<br>

## API

| 메서드 | 경로 | 인증 | 설명 |
|---|---|---|---|
| POST | `/api-token-auth/` | 없음 | `username`, `password` → `{"token": "..."}` |
| GET | `/api_root/Post/` | 없음 | 게시물 전체 (JSON 배열, ch05 앱 호환) |
| POST | `/api_root/Post/` | 토큰 | 게시물 작성 (multipart, `image` 포함) |
| GET·PUT·PATCH·DELETE | `/api_root/Post/<id>/` | 조회 없음, 변경 토큰 | 게시물 1건 |
| GET | `/api/images/` | 토큰 | 이미지 목록 (페이지·필터) |
| GET | `/api/images/<id>/` | 토큰 | 이미지 게시물 1건 |
| GET | `/api/images/<id>/image/` | 토큰 | 이미지 파일 바이트 |
| GET | `/api/images/stats/` | 토큰 | 객체별·날짜별 건수 |
| GET | `/api/me/` | 토큰 | 토큰 확인 |

토큰 헤더는 `Authorization: Token <key>`(ch05 앱)와 `Authorization: JWT <key>`(ch08 Edge) 둘 다 받습니다.
자세한 파라미터와 응답 형식은 저장소 최상위 `NOTES.md` 의 API 절에 있습니다.

<br>

## PythonAnywhere 배포

| 항목 | 값 |
|---|---|
| 서비스 주소 | https://jun92.pythonanywhere.com |
| WSGI | `mysite.wsgi` (`DJANGO_SETTINGS_MODULE=mysite.settings`), WSGI 파일 안에서 `os.environ['DJANGO_SECRET_KEY']` 등을 설정 |
| Static | URL `/static/` → `<소스 경로>/static` (`python manage.py collectstatic`) |
| Media | URL `/media/` → `<소스 경로>/media` |

`DJANGO_DEBUG=False` 이면 Django 가 `/media/` 를 직접 내주지 않습니다.
그래서 Web 탭의 Static files 에 `/media/` 매핑이 꼭 있어야 이미지가 보입니다.
