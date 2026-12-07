# 실습과제03 · Django 이미지 블로그 + REST API

**모바일/웹서비스프로젝트 · 황준하 (hjnMavis) · 2026-12-08 기준**

이미지를 올릴 수 있는 Django 블로그와, 새 게시글을 만드는 RESTful API(`/api_root/Post/`)를 구현한 과제입니다.
예비 코드 [kiokahn/web_blog](https://github.com/kiokahn/web_blog) 위에서 강의 자료 「ch03 Django, 이미지 블로그와 REST API v1.5」의 전체 실습을 진행했습니다.

| 제출 항목 | URL |
|---|---|
| GitHub | https://github.com/hjnMavis/mws-lab03-web-blog |
| PythonAnywhere | https://hjnMavis.pythonanywhere.com (배포 예정) |

<br>

## 구현 내용

### 이미지 블로그

- **모델**: `Post.image = ImageField(upload_to='blog_image/%Y/%m/%d/', default='blog_image/default_error.png')`
- **미디어 설정**: `MEDIA_URL = '/media/'`, `MEDIA_ROOT = BASE_DIR / 'media/'`, `mysite/urls.py` 에 static·media URL 패턴 추가
- **화면**
  - 목록(`/`), 상세(`/post/<pk>/`) 에 이미지 출력 (`.blog-image-list { object-fit: cover; }`)
  - 새 글(`/post/new/`)·수정(`/post/<pk>/edit/`) 폼에서 이미지 업로드 (`enctype="multipart/form-data"`, `request.FILES`)
  - 새 글·수정은 로그인 필요 (`/admin/` 로 로그인)
- **관리자**: `/admin/` 에서 Post 등록·이미지 확인

### REST API (Django REST framework)

- **Serializer**: `PostSerializer` — `author, title, text, created_date, published_date, image`
- **ViewSet**: `blogImage(ModelViewSet)` 을 `DefaultRouter` 에 `Post` 로 등록 → `/api_root/Post/`
- **토큰 인증**: `rest_framework.authtoken` + `/api-token-auth/`
  - 헤더는 강의 자료와 같은 `Authorization: JWT <토큰>` 형식 (`blog/authentication.py`)
  - 조회(GET)는 누구나, 작성(POST)은 인증 필요
  - `author` 를 보내지 않으면 토큰의 사용자가 작성자가 됨

| 메서드 | 경로 | 설명 | 인증 |
|---|---|---|---|
| GET | `/api_root/` | API 루트 | 불필요 |
| GET | `/api_root/Post/` | 게시글 목록 (JSON 배열) | 불필요 |
| POST | `/api_root/Post/` | 새 게시글 작성 (multipart, 이미지 포함) | `JWT <토큰>` |
| POST | `/api-token-auth/` | username/password → 토큰 발급 | 불필요 |

<br>

## 로컬 실행 방법

```bash
git clone https://github.com/hjnMavis/mws-lab03-web-blog.git
cd mws-lab03-web-blog
python3 -m venv ./venv          # Python 3.10 ~ 3.13
source ./venv/bin/activate      # Windows: .\venv\Scripts\activate
pip install -r requirements.txt

python manage.py migrate
python manage.py createsuperuser
python manage.py drf_create_token <username>   # API 토큰 발급
python manage.py runserver
```

- 블로그: http://127.0.0.1:8000/
- 관리자: http://127.0.0.1:8000/admin/
- API 루트: http://127.0.0.1:8000/api_root/

테스트:

```bash
python manage.py test blog
```

<br>

## API 사용 예시 (curl)

토큰 발급:

```bash
curl -X POST -F "username=admin" -F "password=<비밀번호>" http://127.0.0.1:8000/api-token-auth/
# {"token":"<토큰>"}
```

목록 조회:

```bash
curl -H 'Accept: application/json' http://127.0.0.1:8000/api_root/Post/
```

이미지를 포함한 새 게시글 작성:

```bash
curl -X POST -S \
  -H "Authorization: JWT <토큰>" \
  -H 'Accept: application/json' \
  -F "title=제목2" \
  -F "text=API 내용2" \
  -F "created_date=2026-06-07T18:34:00+09:00" \
  -F "published_date=2026-06-07T18:34:00+09:00" \
  -F "image=@./figure.jpg;type=image/jpg" \
  http://127.0.0.1:8000/api_root/Post/
# HTTP 201, {"author":1,"title":"제목2", ..., "image":"http://127.0.0.1:8000/media/blog_image/..."}
```

`-F "author=1"` 처럼 작성자를 직접 지정할 수도 있습니다.
Python 클라이언트 예시는 [`test_api.py`](test_api.py) 에 있습니다 (`pip install requests` 필요).

<br>

## PythonAnywhere 배포 메모

| 항목 | 값 |
|---|---|
| 소스 경로 | `/home/hjnMavis/mws-lab03-web-blog` |
| WSGI | `mysite.wsgi` (`DJANGO_SETTINGS_MODULE=mysite.settings`) |
| Static | URL `/static/` → `/home/hjnMavis/mws-lab03-web-blog/static` (`python manage.py collectstatic`) |
| Media | URL `/media/` → `/home/hjnMavis/mws-lab03-web-blog/media` |
| 환경변수 | `DJANGO_SECRET_KEY` (운영용 키), 선택: `DJANGO_DEBUG=False` |

`ALLOWED_HOSTS` 에는 `127.0.0.1`, `localhost`, `.pythonanywhere.com` 이 들어 있습니다.
