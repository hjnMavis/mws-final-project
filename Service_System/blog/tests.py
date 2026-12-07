import io
import shutil
import tempfile

from django.contrib.auth.models import User
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from django.urls import reverse
from django.utils import timezone
from PIL import Image
from rest_framework.authtoken.models import Token
from rest_framework.test import APIClient

from .models import Post

TEMP_MEDIA = tempfile.mkdtemp()


def tearDownModule():
    shutil.rmtree(TEMP_MEDIA, ignore_errors=True)


def make_jpg(name='figure.jpg'):
    buf = io.BytesIO()
    Image.new('RGB', (32, 32), (255, 148, 0)).save(buf, format='JPEG')
    return SimpleUploadedFile(name, buf.getvalue(), content_type='image/jpeg')


@override_settings(MEDIA_ROOT=TEMP_MEDIA)
class PostApiTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user('tester', password='pw-for-test-only')
        self.token = Token.objects.create(user=self.user)
        self.client = APIClient()
        self.url = '/api_root/Post/'

    def _payload(self):
        return {
            'title': '제목2',
            'text': 'API 내용2',
            'created_date': '2026-06-07T18:34:00+09:00',
            'published_date': '2026-06-07T18:34:00+09:00',
            'image': make_jpg(),
        }

    def test_list_is_public_json_array(self):
        Post.objects.create(author=self.user, title='hello', text='t', published_date=timezone.now())
        res = self.client.get(self.url, HTTP_ACCEPT='application/json')
        self.assertEqual(res.status_code, 200)
        self.assertEqual(res.json()[0]['title'], 'hello')

    def test_create_with_jwt_keyword_token_and_image(self):
        self.client.credentials(HTTP_AUTHORIZATION=f'JWT {self.token.key}')
        res = self.client.post(self.url, self._payload(), format='multipart')
        self.assertEqual(res.status_code, 201, res.content)
        post = Post.objects.get()
        self.assertEqual(post.author, self.user)  # author 생략 시 토큰 사용자
        self.assertTrue(post.image.name.startswith('blog_image/'))
        self.assertIn('/media/blog_image/', res.json()['image'])

    def test_create_with_explicit_author(self):
        self.client.credentials(HTTP_AUTHORIZATION=f'JWT {self.token.key}')
        data = self._payload()
        data['author'] = self.user.pk
        res = self.client.post(self.url, data, format='multipart')
        self.assertEqual(res.status_code, 201, res.content)
        self.assertEqual(res.json()['author'], self.user.pk)

    def test_create_without_token_is_rejected(self):
        res = self.client.post(self.url, self._payload(), format='multipart')
        self.assertIn(res.status_code, (401, 403))
        self.assertEqual(Post.objects.count(), 0)

    def test_create_with_wrong_token_is_rejected(self):
        self.client.credentials(HTTP_AUTHORIZATION='JWT not-a-real-token')
        res = self.client.post(self.url, self._payload(), format='multipart')
        self.assertEqual(res.status_code, 401)

    def test_obtain_token_endpoint(self):
        res = self.client.post('/api-token-auth/', {'username': 'tester', 'password': 'pw-for-test-only'})
        self.assertEqual(res.status_code, 200)
        self.assertEqual(res.json()['token'], self.token.key)


@override_settings(MEDIA_ROOT=TEMP_MEDIA)
class BlogPageTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user('writer', password='pw-for-test-only')

    def test_post_list_and_detail_show_image(self):
        post = Post.objects.create(author=self.user, title='우주이야기', text='본문',
                                   image=make_jpg('space.jpg'), published_date=timezone.now())
        res = self.client.get(reverse('post_list'))
        self.assertContains(res, '우주이야기')
        self.assertContains(res, post.image.url)
        res = self.client.get(reverse('post_detail', kwargs={'pk': post.pk}))
        self.assertContains(res, post.image.url)

    def test_post_new_requires_login(self):
        res = self.client.get(reverse('post_new'))
        self.assertEqual(res.status_code, 302)

    def test_post_new_uploads_image(self):
        self.client.login(username='writer', password='pw-for-test-only')
        res = self.client.post(reverse('post_new'), {'title': '새 글', 'text': '내용', 'image': make_jpg()})
        self.assertEqual(res.status_code, 302)
        post = Post.objects.get(title='새 글')
        self.assertTrue(post.image.name.startswith('blog_image/'))
        self.assertIsNotNone(post.published_date)


# ---------------------------------------------------------------------------
# 공통평가01/02 + FinalTerm: 확장 API 자동 테스트
# ---------------------------------------------------------------------------
import datetime
import os

STUDENT_TAG = os.environ.get('STUDENT_TAG', '4091')  # 학번 뒤 4자리 (테스트 데이터 제목 표시용)


def make_post(user, title, label='', count=0, days_ago=0, **kw):
    when = timezone.now() - datetime.timedelta(days=days_ago)
    return Post.objects.create(author=user, title=f'{title} {STUDENT_TAG}', text=kw.pop('text', 't'),
                               label=label, count=count, created_date=when, published_date=when,
                               image=kw.pop('image', make_jpg()), **kw)


@override_settings(MEDIA_ROOT=TEMP_MEDIA)
class TokenKeywordTests(TestCase):
    """보안키(토큰) 로그인: ch05 'Token' 과 ch03/ch08 'JWT' 키워드를 모두 받는다."""

    def setUp(self):
        self.user = User.objects.create_user('tk', password='pw-for-test-only')
        self.token = Token.objects.create(user=self.user)
        self.client = APIClient()

    def test_token_keyword_like_android_ch05(self):
        self.client.credentials(HTTP_AUTHORIZATION=f'Token {self.token.key}')
        res = self.client.get('/api/me/')
        self.assertEqual(res.status_code, 200)
        self.assertEqual(res.json()['username'], 'tk')

    def test_jwt_keyword_like_edge_ch08(self):
        self.client.credentials(HTTP_AUTHORIZATION=f'JWT {self.token.key}')
        self.assertEqual(self.client.get('/api/me/').status_code, 200)

    def test_me_requires_token(self):
        self.assertEqual(self.client.get('/api/me/').status_code, 401)

    def test_bad_headers_rejected(self):
        for header in ('Token', f'Token {self.token.key} extra', 'Token bogus'):
            self.client.credentials(HTTP_AUTHORIZATION=header)
            self.assertEqual(self.client.get('/api/me/').status_code, 401, header)

    def test_unknown_keyword_is_ignored_as_anonymous(self):
        self.client.credentials(HTTP_AUTHORIZATION=f'Bearer {self.token.key}')
        self.assertEqual(self.client.get('/api/me/').status_code, 401)

    def test_obtain_token_wrong_password(self):
        res = self.client.post('/api-token-auth/', {'username': 'tk', 'password': 'nope'})
        self.assertEqual(res.status_code, 400)


@override_settings(MEDIA_ROOT=TEMP_MEDIA)
class EdgePostCompatTests(TestCase):
    """ch08 Edge 가 /api_root/Post/ 로 올리는 형식 (+ 선택 메타데이터)."""

    def setUp(self):
        self.user = User.objects.create_user('edge', password='pw-for-test-only')
        self.client = APIClient()
        self.client.credentials(HTTP_AUTHORIZATION='JWT ' + Token.objects.create(user=self.user).key)

    def test_edge_post_with_metadata(self):
        now = timezone.now().isoformat()
        res = self.client.post('/api_root/Post/', {
            'title': f'person {STUDENT_TAG}', 'text': 'person, ', 'created_date': now, 'published_date': now,
            'image': make_jpg('cam.jpg'), 'label': 'person', 'count': 2, 'confidence': 0.87, 'source': 'edge-01',
        }, format='multipart')
        self.assertEqual(res.status_code, 201, res.content)
        body = res.json()
        self.assertEqual((body['label'], body['count'], body['source']), ('person', 2, 'edge-01'))
        self.assertIn('id', body)

    def test_lecture_payload_without_metadata_still_works(self):
        now = timezone.now().isoformat()
        res = self.client.post('/api_root/Post/', {'title': 'cup', 'text': 'cup, ', 'created_date': now,
                                                   'published_date': now, 'image': make_jpg()},
                               format='multipart')
        self.assertEqual(res.status_code, 201, res.content)
        self.assertEqual(res.json()['label'], '')

    def test_post_detail_update_delete(self):
        post = make_post(self.user, 'mine')
        url = f'/api_root/Post/{post.pk}/'
        self.assertEqual(self.client.get(url).json()['id'], post.pk)
        res = self.client.patch(url, {'text': 'edited'}, format='multipart')
        self.assertEqual(res.status_code, 200, res.content)
        self.assertEqual(self.client.delete(url).status_code, 204)
        self.assertFalse(Post.objects.filter(pk=post.pk).exists())

    def test_missing_title_is_400(self):
        res = self.client.post('/api_root/Post/', {'text': 'x', 'image': make_jpg()}, format='multipart')
        self.assertEqual(res.status_code, 400)
        self.assertIn('title', res.json())

    def test_non_image_file_is_400(self):
        bad = SimpleUploadedFile('a.jpg', b'not an image', content_type='image/jpeg')
        res = self.client.post('/api_root/Post/', {'title': 't', 'text': 'x', 'image': bad}, format='multipart')
        self.assertEqual(res.status_code, 400)
        self.assertIn('image', res.json())


@override_settings(MEDIA_ROOT=TEMP_MEDIA)
class ImageListApiTests(TestCase):
    """FinalTerm 2-4: 이미지 목록·획득 API (/api/images/)."""

    def setUp(self):
        self.user = User.objects.create_user('viewer', password='pw-for-test-only')
        self.client = APIClient()
        self.client.credentials(HTTP_AUTHORIZATION='Token ' + Token.objects.create(user=self.user).key)
        self.p_old = make_post(self.user, 'old person', 'person', 1, days_ago=3)
        self.p_cat = make_post(self.user, 'cat', 'cat', 1, days_ago=1, source='edge-02')
        self.p_new = make_post(self.user, 'new person', 'person', 3, days_ago=0, text='two people at door')

    def ids(self, res):
        self.assertEqual(res.status_code, 200, res.content)
        return [r['id'] for r in res.json()['results']]

    def test_requires_auth(self):
        self.assertEqual(APIClient().get('/api/images/').status_code, 401)
        self.assertEqual(APIClient().get(f'/api/images/{self.p_new.pk}/').status_code, 401)

    def test_session_login_works_in_browser(self):
        c = APIClient()
        c.login(username='viewer', password='pw-for-test-only')
        self.assertEqual(c.get('/api/images/').status_code, 200)

    def test_list_is_paginated_newest_first(self):
        res = self.client.get('/api/images/')
        body = res.json()
        self.assertEqual(body['count'], 3)
        self.assertEqual(self.ids(res), [self.p_new.pk, self.p_cat.pk, self.p_old.pk])
        self.assertIsNone(body['previous'])
        first = body['results'][0]
        self.assertEqual(first['author'], 'viewer')
        self.assertTrue(first['image'].startswith('http://testserver/media/blog_image/'))
        self.assertTrue(first['image_file_url'].endswith(f'/api/images/{self.p_new.pk}/image/'))
        self.assertIn(STUDENT_TAG, first['title'])

    def test_page_size_and_next(self):
        res = self.client.get('/api/images/?page_size=2')
        self.assertEqual(len(res.json()['results']), 2)
        self.assertIn('page=2', res.json()['next'])
        res2 = self.client.get('/api/images/?page_size=2&page=2')
        self.assertEqual(self.ids(res2), [self.p_old.pk])

    def test_page_out_of_range_404(self):
        self.assertEqual(self.client.get('/api/images/?page=99').status_code, 404)

    def test_ordering(self):
        self.assertEqual(self.ids(self.client.get('/api/images/?ordering=created_date'))[0], self.p_old.pk)
        self.assertEqual(self.client.get('/api/images/?ordering=title').status_code, 400)

    def test_retrieve_one(self):
        res = self.client.get(f'/api/images/{self.p_cat.pk}/')
        self.assertEqual(res.status_code, 200)
        self.assertEqual(res.json()['label'], 'cat')
        self.assertEqual(self.client.get('/api/images/999999/').status_code, 404)

    def test_get_image_bytes(self):
        res = self.client.get(f'/api/images/{self.p_cat.pk}/image/')
        self.assertEqual(res.status_code, 200)
        self.assertEqual(res['Content-Type'], 'image/jpeg')
        data = b''.join(res.streaming_content)
        self.assertTrue(data.startswith(b'\xff\xd8'))  # JPEG SOI

    def test_get_image_missing_file_404(self):
        self.p_cat.image.storage.delete(self.p_cat.image.name)
        self.assertEqual(self.client.get(f'/api/images/{self.p_cat.pk}/image/').status_code, 404)

    def test_read_only(self):
        res = self.client.post('/api/images/', {'title': 'x'})
        self.assertEqual(res.status_code, 405)

    # ---- F2: 필터 ----
    def test_filter_by_label(self):
        self.assertEqual(self.ids(self.client.get('/api/images/?label=person')), [self.p_new.pk, self.p_old.pk])
        self.assertEqual(len(self.ids(self.client.get('/api/images/?label=person,cat'))), 3)
        self.assertEqual(self.ids(self.client.get('/api/images/?label=dog')), [])

    def test_filter_by_date(self):
        today = timezone.localdate()
        res = self.client.get(f'/api/images/?date_from={today - datetime.timedelta(days=1)}&date_to={today}')
        self.assertEqual(self.ids(res), [self.p_new.pk, self.p_cat.pk])
        self.assertEqual(self.client.get('/api/images/?date_from=2026-13-01').status_code, 400)

    def test_filter_q_min_count_since_source(self):
        self.assertEqual(self.ids(self.client.get('/api/images/?q=door')), [self.p_new.pk])
        self.assertEqual(self.ids(self.client.get('/api/images/?min_count=2')), [self.p_new.pk])
        self.assertEqual(self.ids(self.client.get(f'/api/images/?since_id={self.p_cat.pk}')), [self.p_new.pk])
        self.assertEqual(self.ids(self.client.get('/api/images/?source=edge-02')), [self.p_cat.pk])
        self.assertEqual(self.client.get('/api/images/?min_count=-1').status_code, 400)
        self.assertEqual(self.client.get('/api/images/?since_id=abc').status_code, 400)

    def test_stats(self):
        res = self.client.get('/api/images/stats/')
        self.assertEqual(res.status_code, 200)
        body = res.json()
        self.assertEqual(body['total'], 3)
        self.assertEqual(body['latest_id'], self.p_new.pk)
        self.assertEqual(body['by_label'], [{'label': 'person', 'count': 2}, {'label': 'cat', 'count': 1}])
        self.assertEqual(sum(d['count'] for d in body['by_day']), 3)
        self.assertEqual(self.client.get('/api/images/stats/?label=cat').json()['total'], 1)

    def test_legacy_list_still_json_array(self):
        res = self.client.get('/api_root/Post/', HTTP_ACCEPT='application/json')
        self.assertIsInstance(res.json(), list)
        self.assertEqual(len(res.json()), 3)


@override_settings(MEDIA_ROOT=TEMP_MEDIA)
class LoginPageAndAdminTests(TestCase):
    def setUp(self):
        self.admin = User.objects.create_superuser('boss', password='pw-for-test-only')

    def test_login_page_and_redirect(self):
        self.assertEqual(self.client.get('/accounts/login/').status_code, 200)
        res = self.client.post('/accounts/login/', {'username': 'boss', 'password': 'pw-for-test-only'})
        self.assertRedirects(res, '/', fetch_redirect_response=False)
        self.assertContains(self.client.get('/'), 'Logout')

    def test_admin_changelist_with_filters(self):
        make_post(self.admin, 'adm', 'person', 1)
        self.client.login(username='boss', password='pw-for-test-only')
        res = self.client.get('/admin/blog/post/?label__exact=person')
        self.assertContains(res, f'adm {STUDENT_TAG}')

    def test_post_list_shows_label_badge(self):
        make_post(self.admin, 'badge', 'person', 2)
        self.assertContains(self.client.get('/'), 'label-info')


@override_settings(MEDIA_ROOT=TEMP_MEDIA)
class BlogEditPageTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user('editor', password='pw-for-test-only')
        self.client.login(username='editor', password='pw-for-test-only')

    def test_new_form_get_and_invalid_post(self):
        self.assertEqual(self.client.get(reverse('post_new')).status_code, 200)
        res = self.client.post(reverse('post_new'), {'title': ''})
        self.assertEqual(res.status_code, 200)  # 폼 오류로 다시 표시

    def test_edit_post(self):
        post = make_post(self.user, 'before')
        url = reverse('post_edit', kwargs={'pk': post.pk})
        self.assertEqual(self.client.get(url).status_code, 200)
        res = self.client.post(url, {'title': f'after {STUDENT_TAG}', 'text': 'x'})
        self.assertEqual(res.status_code, 302)
        post.refresh_from_db()
        self.assertEqual(post.title, f'after {STUDENT_TAG}')

    def test_js_test_page(self):
        self.assertEqual(self.client.get(reverse('js_test')).status_code, 200)


class ReadOnlyAccountTests(TestCase):
    """조회용(readonly 그룹) 계정은 쓰기 불가, 수정·삭제는 글쓴이/관리자만."""

    def setUp(self):
        from django.contrib.auth.models import Group
        from rest_framework.authtoken.models import Token
        self.owner = User.objects.create_user('owner', password='pw-for-test-only')
        self.other = User.objects.create_user('other', password='pw-for-test-only')
        self.ro = User.objects.create_user('ro', password='pw-for-test-only')
        self.ro.groups.add(Group.objects.get_or_create(name='readonly')[0])
        self.post = Post.objects.create(author=self.owner, title='4091 권한 테스트', text='t')
        self.tok = {u.username: Token.objects.create(user=u).key for u in (self.owner, self.other, self.ro)}

    def _h(self, name):
        return {'HTTP_AUTHORIZATION': 'JWT ' + self.tok[name]}

    def test_readonly_can_read(self):
        self.assertEqual(self.client.get('/api_root/Post/', **self._h('ro')).status_code, 200)
        self.assertEqual(self.client.get('/api/images/', **self._h('ro')).status_code, 200)

    def test_readonly_cannot_create(self):
        r = self.client.post('/api_root/Post/', {'title': 'x', 'text': 'y'}, **self._h('ro'))
        self.assertEqual(r.status_code, 403)

    def test_readonly_cannot_delete(self):
        r = self.client.delete(f'/api_root/Post/{self.post.pk}/', **self._h('ro'))
        self.assertEqual(r.status_code, 403)
        self.assertTrue(Post.objects.filter(pk=self.post.pk).exists())

    def test_other_user_cannot_delete(self):
        r = self.client.delete(f'/api_root/Post/{self.post.pk}/', **self._h('other'))
        self.assertEqual(r.status_code, 403)

    def test_owner_can_patch(self):
        r = self.client.patch(f'/api_root/Post/{self.post.pk}/', {'title': '4091 수정'},
                              content_type='application/json', **self._h('owner'))
        self.assertEqual(r.status_code, 200)

    def test_readonly_html_new_forbidden(self):
        self.client.login(username='ro', password='pw-for-test-only')
        self.assertEqual(self.client.get('/post/new/').status_code, 403)

    def test_other_user_html_edit_forbidden(self):
        self.client.login(username='other', password='pw-for-test-only')
        self.assertEqual(self.client.get(f'/post/{self.post.pk}/edit/').status_code, 403)
