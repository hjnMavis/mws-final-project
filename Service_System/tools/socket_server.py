"""Client Request Protocol 검증용 소켓 서버 (ch05 24쪽, 공통평가01 ID7).

Django 대신 이 서버를 같은 포트로 띄우고 앱에서 '동기화'를 누르면,
앱이 보낸 HTTP 요청 원문(Request Line + Header)을 파일로 저장한다.

    python tools/socket_server.py --port 8000 --out request.txt
    # 저장된 request.txt 를 VSCode 로 열어 캡처
"""
import argparse
import datetime
import socket

parser = argparse.ArgumentParser()
parser.add_argument('--host', default='0.0.0.0')
parser.add_argument('--port', type=int, default=8000)
parser.add_argument('--out', default='request.txt')
args = parser.parse_args()

with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as srv:
    srv.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    srv.bind((args.host, args.port))
    srv.listen(1)
    print(f'listening on {args.host}:{args.port} ... (Ctrl+C 로 종료)')
    while True:
        conn, addr = srv.accept()
        with conn:
            conn.settimeout(3)
            data = b''
            try:
                while b'\r\n\r\n' not in data:
                    chunk = conn.recv(4096)
                    if not chunk:
                        break
                    data += chunk
            except socket.timeout:
                pass
            text = data.decode('utf-8', errors='replace')
            stamp = datetime.datetime.now().isoformat(timespec='seconds')
            with open(args.out, 'a', encoding='utf-8') as f:
                f.write(f'# {stamp} from {addr[0]}:{addr[1]}\n{text}\n')
            print(f'[{stamp}] {addr[0]} -> saved to {args.out}\n{text}')
            body = b'[]'
            conn.sendall(b'HTTP/1.1 200 OK\r\nContent-Type: application/json\r\nContent-Length: '
                         + str(len(body)).encode() + b'\r\nConnection: close\r\n\r\n' + body)
