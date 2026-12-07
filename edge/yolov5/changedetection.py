"""Edge System: 객체 출현 변화 감지(Change Detection) + REST API 게시.

ch08 강의 자료의 ChangeDetection(add, send)을 기반으로 한다.

- 강의 그대로(mode='lecture') : 클래스별로 이전 프레임 0 -> 현재 프레임 1 이 되면 즉시 게시
- 1-3 (기본)  : target_class 로 한 종류의 객체만 추적, 같은 클래스의 여러 개체는 같은 객체로 본다

비밀값은 코드에 두지 않는다. 환경변수로만 받는다 (README/NOTES 의 환경변수 표 참고).
"""
import os
import pathlib
import time
from datetime import datetime

import cv2
import requests


class ChangeDetection:
    result_prev = []
    HOST = 'http://127.0.0.1:8000'
    token = ''
    title = ''
    text = ''

    def __init__(self, names, mode=None, target_class=None, outbox=None, log_dir=None):
        """names: YOLO 클래스 이름 목록(dict 또는 list). 토큰은 EDGE_API_TOKEN 또는 USER/PASSWORD 로 얻는다."""
        self.names = [names[i] for i in range(len(names))]
        self.result_prev = [0 for _ in range(len(self.names))]
        self.HOST = os.environ.get('EDGE_API_HOST', self.HOST).rstrip('/')
        self.tag = os.environ.get('STUDENT_TAG', '4091')
        self.device_name = os.environ.get('EDGE_DEVICE_NAME', 'edge-01')
        self.mode = 'lecture'

        # 1-3: 한 종류의 객체만 추적 ('' 또는 'all' 이면 강의처럼 80개 클래스 전체)
        target = target_class if target_class is not None else os.environ.get('EDGE_TARGET_CLASS', 'person')
        self.target_idx = None
        if target and target != 'all':
            if target not in self.names:
                raise ValueError(f"EDGE_TARGET_CLASS '{target}' 는 COCO 클래스가 아닙니다")
            self.target_idx = self.names.index(target)

        self._last_post_t = None
        self.outbox = False

        # 측정용 이벤트 로그 (게시 건수, 시각)
        self.stats = {'frames': 0, 'events': 0, 'sent': 0, 'queued': 0, 'resent': 0, 'suppressed': 0}
        self.log_path = pathlib.Path(log_dir) / 'edge_events.csv' if log_dir else None
        if self.log_path:
            self.log_path.parent.mkdir(parents=True, exist_ok=True)
            self.log_path.write_text('media_t,frame,label,count,result\n')

        self.token = os.environ.get('EDGE_API_TOKEN', '')
        if not self.token:
            res = requests.post(self.HOST + '/api-token-auth/', {
                'username': os.environ['EDGE_API_USER'],
                'password': os.environ['EDGE_API_PASSWORD'],
            }, timeout=10)
            res.raise_for_status()
            self.token = res.json()['token']  # 토큰 저장 (값은 출력하지 않는다)
        print(f'[CD] host={self.HOST} mode={self.mode} target={target or "all"} '
              '')

    # ------------------------------------------------------------------ add
    def add(self, names, detected_current, save_dir, image, counts=None, confs=None, t=None, frame=0):
        """프레임마다 호출. detected_current[i] = 클래스 i 가 보이면 1.

        counts[i]: 클래스 i 개수, confs[i]: 최고 신뢰도, t: 초 단위 시각(동영상은 영상 시각, 웹캠은 실제 시각).
        """
        t = time.monotonic() if t is None else t
        self.stats['frames'] += 1
        self._frame = frame
        counts = counts or list(detected_current)
        confs = confs or [0.0] * len(detected_current)
        return self._add_lecture(names, detected_current, save_dir, image, counts, confs, t)

    def _add_lecture(self, names, detected_current, save_dir, image, counts, confs, t):
        """ch08 강의 코드와 같은 규칙: 이전 0 -> 현재 1 이면 게시."""
        self.title = ''
        self.text = ''
        change_flag = 0
        best = None
        for i in range(len(self.result_prev)):
            if self.target_idx is not None and i != self.target_idx:
                continue
            if self.result_prev[i] == 0 and detected_current[i] == 1:
                change_flag = 1
                self.title = names[i]
                self.text += names[i] + ', '
                best = i
        self.result_prev = detected_current[:]
        if change_flag == 1:
            self.stats['events'] += 1
            self.send(save_dir, image, label=names[best], count=counts[best], conf=confs[best], t=t)
            return True
        return False

    # ----------------------------------------------------------------- send
    def send(self, save_dir, image, label='', count=0, conf=0.0, t=None, reason='change'):
        now = datetime.now().astimezone()
        save_path = pathlib.Path(os.getcwd()) / save_dir / 'detected' / str(now.year) / str(now.month) / str(now.day)
        save_path.mkdir(parents=True, exist_ok=True)
        full_path = save_path / '{0}-{1}-{2}-{3}.jpg'.format(now.hour, now.minute, now.second, now.microsecond)
        dst = cv2.resize(image, dsize=(320, 240), interpolation=cv2.INTER_AREA)
        cv2.imwrite(str(full_path), dst)

        data = {
            'title': f'{label or self.title} x{count} #{self.tag}',
            'text': f'{self.text}count={count}, conf={conf:.2f}, reason={reason}, device={self.device_name}',
            'created_date': now.isoformat(),
            'published_date': now.isoformat(),
            'label': label, 'count': count, 'confidence': round(float(conf), 4), 'source': self.device_name,
        }
        self._last_post_t = t if t is not None else time.monotonic()
        res = self._post(data, full_path)
        print(res)
        self.stats['sent'] += 1
        self._log(t, label, count, f'sent_{res.status_code}')
        return res

    def _post(self, data, image_path):
        headers = {'Authorization': 'JWT ' + self.token, 'Accept': 'application/json'}
        with open(image_path, 'rb') as f:
            return requests.post(self.HOST + '/api_root/Post/', data=data, files={'image': f},
                                 headers=headers, timeout=10)

    # ----------------------------------------------------------------- misc
    def _log(self, t, label, count, result):
        if self.log_path:
            with open(self.log_path, 'a') as f:
                f.write(f'{(t or 0):.2f},{getattr(self, "_frame", 0)},{label},{count},{result}\n')

    def close(self, duration=None):
        s = self.stats
        line = (f'[CD] summary mode={self.mode} frames={s["frames"]} events={s["events"]} sent={s["sent"]} '
                f'suppressed={s["suppressed"]} queued={s["queued"]} resent={s["resent"]} '
                f'')
        if duration:
            line += f' duration={duration:.1f}s posts_per_min={60 * (s["sent"] + s["resent"]) / duration:.1f}'
        print(line)
        return s
