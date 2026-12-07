"""포토 블로그 API 검증 엔진 (공통평가01 ID6, ch04 unittest 스타일).

실행 중인 서버(로컬 또는 PythonAnywhere)에 실제 HTTP 요청을 보내 API 를 검증한다.
manage.py test 가 Django 내부 테스트 클라이언트로 검증한다면, 이 엔진은 네트워크 너머의 진짜 서버를 검증한다.

    export API_HOST=http://127.0.0.1:8000      # 또는 https://<id>.pythonanywhere.com
    export API_USER=<사용자>  API_PASSWORD=<비밀번호>   # 또는 API_TOKEN=<토큰>
    export STUDENT_TAG=<학번 뒤 4자리>
    python tools/api_test_engine.py -v
    # 커버리지: coverage run tools/api_test_engine.py && coverage html

생성한 테스트 게시물은 마지막에 삭제한다 (KEEP_TEST_POSTS=1 이면 남김).
"""
import io
import os
import unittest
from datetime import datetime, timezone

import requests

HOST = os.environ.get('API_HOST', 'http://127.0.0.1:8000').rstrip('/')
TAG = os.environ.get('STUDENT_TAG', '0000')
TIMEOUT = 10


def tiny_jpeg():
    """테스트용 32x32 JPEG (Pillow 는 서버 requirements 에 포함)."""
    from PIL import Image
    buf = io.BytesIO()
    Image.new('RGB', (32, 32), (255, 148, 0)).save(buf, format='JPEG')
    return buf.getvalue()


def get_token():
    if os.environ.get('API_TOKEN'):
        return os.environ['API_TOKEN']
    res = requests.post(HOST + '/api-token-auth/', {'username': os.environ['API_USER'],
                                                    'password': os.environ['API_PASSWORD']}, timeout=TIMEOUT)
    res.raise_for_status()
    return res.json()['token']


class PhotoBlogApiEngine(unittest.TestCase):
    created = []

    @classmethod
    def setUpClass(cls):
        cls.token = get_token()
        cls.jwt = {'Authorization': 'JWT ' + cls.token, 'Accept': 'application/json'}
        cls.tok = {'Authorization': 'Token ' + cls.token, 'Accept': 'application/json'}

    @classmethod
    def tearDownClass(cls):
        if os.environ.get('KEEP_TEST_POSTS') == '1':
            return
        for pk in cls.created:
            requests.delete(f'{HOST}/api_root/Post/{pk}/', headers=cls.jwt, timeout=TIMEOUT)

    def _create(self, title, **extra):
        now = datetime.now(timezone.utc).isoformat()
        data = {'title': f'{title} {TAG}', 'text': f'api engine {TAG}', 'created_date': now,
                'published_date': now, **extra}
        res = requests.post(HOST + '/api_root/Post/', data=data, headers=self.jwt, timeout=TIMEOUT,
                            files={'image': ('engine.jpg', io.BytesIO(tiny_jpeg()), 'image/jpeg')})
        self.assertEqual(res.status_code, 201, res.text)
        self.created.append(res.json()['id'])
        return res.json()

    # --- ch05: /api_root/Post/ ---
    def test_01_get_list_is_json_array(self):
        res = requests.get(HOST + '/api_root/Post/', headers=self.tok, timeout=TIMEOUT)
        self.assertEqual(res.status_code, 200)
        self.assertEqual(res.headers['Content-Type'], 'application/json')
        self.assertIsInstance(res.json(), list)

    def test_02_post_multipart_with_image(self):
        body = self._create('engine post', label='person', count=1)
        self.assertTrue(body['image'].startswith('http'))
        img = requests.get(body['image'], timeout=TIMEOUT)
        self.assertEqual(img.status_code, 200)

    def test_03_post_without_token_rejected(self):
        res = requests.post(HOST + '/api_root/Post/', data={'title': 'x', 'text': 'y'}, timeout=TIMEOUT)
        self.assertIn(res.status_code, (401, 403))

    def test_04_wrong_token_rejected(self):
        res = requests.get(HOST + '/api/me/', headers={'Authorization': 'Token wrong'}, timeout=TIMEOUT)
        self.assertEqual(res.status_code, 401)

    # --- FinalTerm 2-4: /api/images/ ---
    def test_05_images_list_paginated(self):
        self._create('engine list')
        res = requests.get(HOST + '/api/images/?page_size=5', headers=self.tok, timeout=TIMEOUT)
        self.assertEqual(res.status_code, 200)
        body = res.json()
        for key in ('count', 'next', 'previous', 'results'):
            self.assertIn(key, body)
        self.assertLessEqual(len(body['results']), 5)

    def test_06_image_detail_and_file(self):
        post = self._create('engine detail')
        res = requests.get(f'{HOST}/api/images/{post["id"]}/', headers=self.tok, timeout=TIMEOUT)
        self.assertEqual(res.json()['title'], f'engine detail {TAG}')
        f = requests.get(f'{HOST}/api/images/{post["id"]}/image/', headers=self.tok, timeout=TIMEOUT)
        self.assertEqual(f.status_code, 200)
        self.assertTrue(f.content.startswith(b'\xff\xd8'))

    def test_07_filter_and_stats(self):
        self._create('engine filter', label='teddy bear', count=2)
        res = requests.get(HOST + '/api/images/', params={'label': 'teddy bear', 'q': TAG},
                           headers=self.tok, timeout=TIMEOUT)
        self.assertGreaterEqual(res.json()['count'], 1)
        self.assertTrue(all(r['label'] == 'teddy bear' for r in res.json()['results']))
        stats = requests.get(HOST + '/api/images/stats/', headers=self.tok, timeout=TIMEOUT).json()
        self.assertIn('teddy bear', [x['label'] for x in stats['by_label']])

    def test_08_bad_filter_is_400(self):
        res = requests.get(HOST + '/api/images/?date_from=yesterday', headers=self.tok, timeout=TIMEOUT)
        self.assertEqual(res.status_code, 400)


if __name__ == '__main__':
    unittest.main()
