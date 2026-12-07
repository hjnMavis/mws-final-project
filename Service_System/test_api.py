"""강의 자료 'Python code를 이용한 테스트' 예제 (서버가 실행 중일 때 별도로 실행).

    API_HOST=http://127.0.0.1:8000 API_USER=admin API_PASSWORD=... IMAGE=./figure.jpg python test_api.py

requests 가 필요하다: pip install requests
"""
import os

import requests

HOST = os.environ.get('API_HOST', 'http://127.0.0.1:8000')
res = requests.post(HOST + '/api-token-auth/', {
    'username': os.environ.get('API_USER', 'admin'),
    'password': os.environ['API_PASSWORD'],
})
res.raise_for_status()
token = res.json()['token']

# 인증이 필요한 요청에 아래의 headers를 붙임
headers = {'Authorization': 'JWT ' + token, 'Accept': 'application/json'}

# Post Create
data = {
    'title': '제목 by code',
    'text': 'API내용 by code',
    'created_date': '2026-06-03T18:34:00+09:00',
    'published_date': '2026-06-03T18:34:00+09:00',
}
with open(os.environ.get('IMAGE', 'figure.jpg'), 'rb') as f:
    res = requests.post(HOST + '/api_root/Post/', data=data, files={'image': f}, headers=headers)
print(res)
print(res.json())
