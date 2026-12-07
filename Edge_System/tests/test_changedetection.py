"""Edge ChangeDetection 단위 테스트 (서버·카메라 없이 프레임 시퀀스로 검증).

    cd Edge_System && .venv/bin/python -m unittest discover -s tests -v
"""
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import numpy as np
import requests

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'yolov5'))
from changedetection import ChangeDetection  # noqa: E402

NAMES = {0: 'person', 1: 'bicycle', 2: 'car', 41: 'cup'}
NAMES = {i: NAMES.get(i, f'c{i}') for i in range(80)}
FPS = 10.0


class FakeResponse:
    def __init__(self, code):
        self.status_code = code

    def __repr__(self):
        return f'<Response [{self.status_code}]>'


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        env = {'EDGE_API_TOKEN': 'test-token', 'EDGE_API_HOST': 'http://edge.test', 'STUDENT_TAG': '4091',
               'EDGE_OUTBOX_DIR': os.path.join(self.tmp.name, 'outbox'),
               'EDGE_ON_FRAMES': '3', 'EDGE_OFF_SECONDS': '3', 'EDGE_COOLDOWN_SECONDS': '10',
               'EDGE_CLOSE_WAIT_SECONDS': '0'}
        p = mock.patch.dict(os.environ, env)
        p.start()
        self.addCleanup(p.stop)
        self.posts = []
        self.server_up = True
        p2 = mock.patch('changedetection.requests.post', side_effect=self._fake_post)
        p2.start()
        self.addCleanup(p2.stop)
        self.img = np.zeros((480, 640, 3), np.uint8)
        cwd = os.getcwd()
        os.chdir(self.tmp.name)
        self.addCleanup(os.chdir, cwd)

    def _fake_post(self, url, data=None, files=None, headers=None, timeout=None):
        if not self.server_up:
            raise requests.ConnectionError('down')
        self.posts.append(dict(data))
        return FakeResponse(201)

    def run_seq(self, cd, seq, cls=0, start_frame=0):
        """seq: 프레임별 개수 목록. FPS 10 기준 영상 시각으로 add() 를 부른다."""
        for k, n in enumerate(seq):
            f = start_frame + k
            det = [0] * 80
            cnt = [0] * 80
            if n:
                det[cls], cnt[cls] = 1, n
            cd.add(NAMES, det, 'runs', self.img, counts=cnt, confs=[0.9] * 80, t=f / FPS, frame=f)
        return start_frame + len(seq)


class LectureModeTests(Base):
    def test_flicker_floods_posts(self):
        cd = ChangeDetection(NAMES, mode='lecture', target_class='person')
        self.run_seq(cd, [1, 0] * 10)  # 2초 동안 1프레임씩 깜빡임
        self.assertEqual(len(self.posts), 10)  # 강의 규칙: 0->1 마다 게시

    def test_new_arrival_not_posted_while_present(self):
        cd = ChangeDetection(NAMES, mode='lecture', target_class='person')
        self.run_seq(cd, [1] * 10 + [2] * 10)
        self.assertEqual(len(self.posts), 1)

    def test_all_classes(self):
        cd = ChangeDetection(NAMES, mode='lecture', target_class='all')
        det = [0] * 80
        det[41] = 1
        cd.add(NAMES, det, 'runs', self.img, t=0)
        self.assertEqual(self.posts[0]['label'], 'cup')


class StableModeTests(Base):
    """F1: 정상 사례와 예외 사례."""

    def cd(self):
        return ChangeDetection(NAMES, mode='stable', target_class='person')

    def test_same_flicker_posts_once(self):
        cd = self.cd()
        self.run_seq(cd, [1] * 5 + [1, 0] * 10)
        self.assertEqual(len(self.posts), 1)

    def test_short_blip_below_threshold_not_posted(self):  # 예외: 2프레임(<3) 오검출
        cd = self.cd()
        self.run_seq(cd, [0] * 5 + [1, 1] + [0] * 50)
        self.assertEqual(self.posts, [])

    def test_appear_leave_appear_posts_twice(self):  # 정상: 확실히 떠났다 다시 옴
        cd = self.cd()
        f = self.run_seq(cd, [1] * 5)
        f = self.run_seq(cd, [0] * 40, start_frame=f)  # 4초 없음 (>3초)
        f = self.run_seq(cd, [0] * 80, start_frame=f)  # 쿨다운(10초) 지남
        self.run_seq(cd, [1] * 5, start_frame=f)
        self.assertEqual(len(self.posts), 2)
        self.assertTrue(self.posts[0]['title'].endswith('#4091'))

    def test_count_increase_posts_after_cooldown(self):
        cd = self.cd()
        f = self.run_seq(cd, [1] * 5)
        f = self.run_seq(cd, [2] * 20, start_frame=f)  # 2초 뒤 2명: 쿨다운 중이라 억제
        self.assertEqual(len(self.posts), 1)
        self.assertEqual(cd.stats['suppressed'], 1)
        self.run_seq(cd, [3] * 5, start_frame=105)  # 10.5초: 3명, 쿨다운 지남
        self.assertEqual([p['count'] for p in self.posts], [1, 3])

    def test_metadata_fields(self):
        cd = self.cd()
        self.run_seq(cd, [2] * 3)
        p = self.posts[0]
        self.assertEqual((p['label'], p['count'], p['source']), ('person', 2, 'edge-01'))

    def test_invalid_target_class(self):
        with self.assertRaises(ValueError):
            ChangeDetection(NAMES, mode='stable', target_class='unicorn')


class OutboxTests(Base):
    """F3: 서버가 꺼져 있어도 Edge 가 멈추지 않고, 복구되면 재전송."""

    def test_lecture_send_crashes_without_outbox(self):
        cd = ChangeDetection(NAMES, mode='lecture', target_class='person', outbox=False)
        self.server_up = False
        with self.assertRaises(requests.ConnectionError):
            self.run_seq(cd, [1])

    def test_queue_and_resend(self):
        cd = ChangeDetection(NAMES, mode='lecture', target_class='person', outbox=True)
        self.server_up = False
        self.run_seq(cd, [1, 0, 1, 0, 1])  # 3건 발생, 모두 실패
        self.assertEqual(cd.stats['queued'], 3)
        self.assertEqual(len(cd.pending()), 3)
        self.server_up = True
        cd.flush_outbox(force=True)
        self.assertEqual(len(self.posts), 3)
        self.assertEqual(cd.pending(), [])
        self.assertEqual(cd.stats['resent'], 3)

    def test_leftover_outbox_sent_on_next_start(self):
        cd = ChangeDetection(NAMES, mode='lecture', target_class='person', outbox=True)
        self.server_up = False
        self.run_seq(cd, [1, 0, 1])
        cd.close()  # 서버가 계속 꺼져 있으면 디스크에 남긴 채 종료
        self.assertEqual(len(cd.pending()), 2)
        self.server_up = True
        cd2 = ChangeDetection(NAMES, mode='lecture', target_class='person', outbox=True)
        self.assertEqual(cd2.pending(), [])
        self.assertEqual(len(self.posts), 2)

    def test_client_error_moves_to_failed(self):
        cd = ChangeDetection(NAMES, mode='lecture', target_class='person', outbox=True)
        self.server_up = False
        self.run_seq(cd, [1])
        with mock.patch('changedetection.requests.post', return_value=FakeResponse(400)):
            cd.flush_outbox(force=True)
        self.assertEqual(cd.pending(), [])
        self.assertEqual(len(list((cd.outbox_dir / 'failed').glob('*.json'))), 1)


if __name__ == '__main__':
    unittest.main()
