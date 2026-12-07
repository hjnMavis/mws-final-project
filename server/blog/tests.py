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
