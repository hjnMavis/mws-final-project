"""Edge System: 객체 출현 변화 감지(Change Detection) + REST API 게시.

ch08 강의 자료의 ChangeDetection(add, send)을 기반으로 한다.

- 강의 그대로(mode='lecture') : 클래스별로 이전 프레임 0 -> 현재 프레임 1 이 되면 즉시 게시
- 1-3 (기본)  : target_class 로 한 종류의 객체만 추적, 같은 클래스의 여러 개체는 같은 객체로 본다
- F1 (자유)   : mode='stable'  -> 깜빡임 억제(연속 N프레임 확인) + 사라짐 확인(M초) + 최소 게시 간격
- F3 (자유)   : outbox=True    -> 서버/네트워크 오류 시 이미지·메타데이터를 outbox 에 저장하고 나중에 재전송

비밀값은 코드에 두지 않는다. 환경변수로만 받는다 (README/NOTES 의 환경변수 표 참고).
"""
import json
import os
import pathlib
import time
from datetime import datetime

import cv2
import requests


def _env_float(name, default):
    return float(os.environ.get(name, default))


def _env_int(name, default):
    return int(os.environ.get(name, default))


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
        self.mode = mode or os.environ.get('EDGE_CD_MODE', 'stable')
        if self.mode not in ('lecture', 'stable'):
            raise ValueError("mode 는 'lecture' 또는 'stable'")

        # 1-3: 한 종류의 객체만 추적 ('' 또는 'all' 이면 강의처럼 80개 클래스 전체)
        target = target_class if target_class is not None else os.environ.get('EDGE_TARGET_CLASS', 'person')
        self.target_idx = None
        if target and target != 'all':
            if target not in self.names:
                raise ValueError(f"EDGE_TARGET_CLASS '{target}' 는 COCO 클래스가 아닙니다")
            self.target_idx = self.names.index(target)

        # F1 파라미터 (임계값은 NOTES.md F1 에서 근거 설명)
        self.on_frames = _env_int('EDGE_ON_FRAMES', 3)          # 연속 N프레임 보여야 '나타남' 확정
        self.off_seconds = _env_float('EDGE_OFF_SECONDS', 3.0)  # M초 연속 안 보여야 '사라짐' 확정
        self.cooldown = _env_float('EDGE_COOLDOWN_SECONDS', 10.0)  # 게시 사이 최소 간격
        self._seen_streak = 0
        self._last_seen_t = None
        self._present = False
        self._posted_count = 0     # 현재 '있음' 구간에서 마지막으로 게시한 개수
        self._count_streak = (0, 0)  # (개수, 연속 프레임 수)
        self._last_post_t = None
        self._last_event = None

        # F3 outbox
        self.outbox = outbox if outbox is not None else os.environ.get('EDGE_OUTBOX', '1') == '1'
        self.outbox_dir = pathlib.Path(os.environ.get('EDGE_OUTBOX_DIR', pathlib.Path.cwd() / 'outbox'))
        self.retry_seconds = _env_float('EDGE_RETRY_SECONDS', 5.0)
        self.close_wait = _env_float('EDGE_CLOSE_WAIT_SECONDS', 30.0)  # 종료 전 재전송을 기다리는 최대 시간
        self._next_retry = 0.0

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
        if self.outbox and self.pending():  # 지난 실행에서 못 보낸 게시물부터 보낸다
            print(f'[CD] outbox 에 남은 {len(self.pending())}건 재전송 시도')
            self.flush_outbox(force=True)
        print(f'[CD] host={self.HOST} mode={self.mode} target={target or "all"} '
              f'on={self.on_frames}f off={self.off_seconds}s cooldown={self.cooldown}s outbox={self.outbox}')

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
        if self.outbox:
            self.flush_outbox(t)

        if self.mode == 'lecture':
            return self._add_lecture(names, detected_current, save_dir, image, counts, confs, t)
        return self._add_stable(names, detected_current, save_dir, image, counts, confs, t)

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

    def _add_stable(self, names, detected_current, save_dir, image, counts, confs, t):
        """F1: 깜빡임 억제 + 사라짐 확인 + 최소 게시 간격 (한 종류의 객체 기준)."""
        idx = self.target_idx
        if idx is None:  # stable 모드는 한 종류만 추적한다 (기본 person)
            idx = self.target_idx = self.names.index('person')
        n = counts[idx] if detected_current[idx] else 0

        if n > 0:
            self._seen_streak += 1
            self._last_seen_t = t
            c, k = self._count_streak
            self._count_streak = (n, k + 1) if n == c else (n, 1)
        else:
            self._seen_streak = 0
            self._count_streak = (0, 0)
            # M초 이상 안 보이면 '사라짐' 확정 -> 다음 출현을 새 이벤트로 본다
            if self._present and (self._last_seen_t is None or t - self._last_seen_t >= self.off_seconds):
                self._present = False
                self._posted_count = 0
            return False

        reason = None
        if not self._present and self._seen_streak >= self.on_frames:
            self._present = True
            reason = 'appear'
        elif self._present and self._count_streak[1] >= self.on_frames and self._count_streak[0] > self._posted_count:
            reason = 'more'  # 같은 객체 종류가 더 늘어남 (예: 1명 -> 2명)
        if reason is None:
            return False

        stable_n = self._count_streak[0]
        key = (reason, stable_n)
        if key != self._last_event:  # 같은 이벤트가 프레임마다 반복 집계되지 않게 한다
            self.stats['events'] += 1
        if self._last_post_t is not None and t - self._last_post_t < self.cooldown:
            if key != self._last_event:
                self.stats['suppressed'] += 1
                self._log(t, names[idx], stable_n, f'suppressed_{reason}')
            self._last_event = key
            return False
        self._last_event = None
        self.title = names[idx]
        self.text = f'{names[idx]}, '
        self._posted_count = stable_n
        self.send(save_dir, image, label=names[idx], count=stable_n, conf=confs[idx], t=t, reason=reason)
        return True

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
        if not self.outbox:  # 강의 코드와 같이 예외를 그대로 올린다
            res = self._post(data, full_path)
            print(res)
            self.stats['sent'] += 1
            self._log(t, label, count, f'sent_{res.status_code}')
            return res
        try:
            res = self._post(data, full_path)
            if res.status_code >= 500:
                raise requests.HTTPError(f'server {res.status_code}')
            print(res, data['title'])
            if res.status_code == 201:
                self.stats['sent'] += 1
            self._log(t, label, count, f'sent_{res.status_code}')
            return res
        except (requests.ConnectionError, requests.Timeout, requests.HTTPError) as e:
            self._enqueue(data, full_path)
            print(f'[CD] 전송 실패 -> outbox 저장 ({type(e).__name__})')
            self._log(t, label, count, 'queued')
            return None

    def _post(self, data, image_path):
        headers = {'Authorization': 'JWT ' + self.token, 'Accept': 'application/json'}
        with open(image_path, 'rb') as f:
            return requests.post(self.HOST + '/api_root/Post/', data=data, files={'image': f},
                                 headers=headers, timeout=10)

    # --------------------------------------------------------------- F3 outbox
    def _enqueue(self, data, image_path):
        self.outbox_dir.mkdir(parents=True, exist_ok=True)
        item = self.outbox_dir / f'{time.time_ns()}.json'
        item.write_text(json.dumps({'data': data, 'image': str(image_path)}, ensure_ascii=False))
        self.stats['queued'] += 1

    def pending(self):
        return sorted(self.outbox_dir.glob('*.json')) if self.outbox_dir.exists() else []

    def flush_outbox(self, t=None, force=False):
        """outbox 에 쌓인 게시물을 오래된 순서로 재전송. 실패하면 retry_seconds 뒤 다시 시도."""
        now = time.monotonic()
        if not force and now < self._next_retry:
            return 0
        sent = 0
        for item in self.pending():
            job = json.loads(item.read_text())
            try:
                res = self._post(job['data'], job['image'])
            except (requests.ConnectionError, requests.Timeout):
                self._next_retry = now + self.retry_seconds
                return sent
            if res.status_code >= 500:
                self._next_retry = now + self.retry_seconds
                return sent
            if res.status_code == 201:
                sent += 1
                self.stats['resent'] += 1
                item.unlink()
            else:  # 4xx: 다시 보내도 실패하므로 failed 로 옮긴다
                failed = self.outbox_dir / 'failed'
                failed.mkdir(exist_ok=True)
                item.rename(failed / item.name)
            self._log(t, job['data'].get('label', ''), job['data'].get('count', 0), f'resent_{res.status_code}')
        self._next_retry = now + self.retry_seconds
        return sent

    # ----------------------------------------------------------------- misc
    def _log(self, t, label, count, result):
        if self.log_path:
            with open(self.log_path, 'a') as f:
                f.write(f'{(t or 0):.2f},{getattr(self, "_frame", 0)},{label},{count},{result}\n')

    def close(self, duration=None):
        deadline = time.monotonic() + self.close_wait
        while self.outbox and self.pending() and time.monotonic() < deadline:
            self.flush_outbox(force=True)
            if self.pending():
                time.sleep(min(self.retry_seconds, max(0.0, deadline - time.monotonic())))
        s = self.stats
        line = (f'[CD] summary mode={self.mode} frames={s["frames"]} events={s["events"]} sent={s["sent"]} '
                f'suppressed={s["suppressed"]} queued={s["queued"]} resent={s["resent"]} '
                f'pending={len(self.pending()) if self.outbox else 0}')
        if duration:
            line += f' duration={duration:.1f}s posts_per_min={60 * (s["sent"] + s["resent"]) / duration:.1f}'
        print(line)
        return s
