"""NXFusion private room transport prototype, loopback only; no game integration."""
from __future__ import annotations
import hmac, json, re, secrets, socket, socketserver, struct, threading, time, statistics, sys
MAX_FRAME = 65536
TIMEOUT = 3.0


def read_exact(sock, n):
    data = bytearray()
    while len(data) < n:
        block = sock.recv(n-len(data))
        if not block: raise EOFError('Connection closed')
        data.extend(block)
    return bytes(data)


def read_frame(sock):
    n = struct.unpack('!I', read_exact(sock, 4))[0]
    if not 1 <= n <= MAX_FRAME: raise ValueError('Invalid frame length')
    return read_exact(sock, n)


def send_frame(sock, data):
    if not isinstance(data, bytes) or not 1 <= len(data) <= MAX_FRAME:
        raise ValueError('Invalid frame')
    sock.sendall(struct.pack('!I', len(data)) + data)


class Peer:
    def __init__(self, sock):
        self.sock = sock
        self.lock = threading.Lock()
    def send(self, data):
        with self.lock: send_frame(self.sock, data)


class Room(socketserver.ThreadingTCPServer):
    daemon_threads = True
    allow_reuse_address = True
    def __init__(self, title, build):
        if not re.fullmatch('[0-9A-F]{16}', title) or not re.fullmatch('[0-9a-f]{32}', build):
            raise ValueError('Invalid title or build identifier')
        self.title, self.build = title, build
        self.token = secrets.token_hex(32)
        self.lock = threading.Lock()
        self.peers = {}
        self.slots = threading.BoundedSemaphore(8)
        super().__init__(('127.0.0.1', 0), Handler)
    def process_request(self, request, client_address):
        if not self.slots.acquire(False):
            self.shutdown_request(request)
            return
        try: super().process_request(request, client_address)
        except BaseException:
            self.slots.release(); raise
    def process_request_thread(self, request, client_address):
        try: super().process_request_thread(request, client_address)
        finally: self.slots.release()
    def authorize(self, hello):
        return (isinstance(hello, dict) and type(hello.get('v')) is int and hello['v'] == 1
                and isinstance(hello.get('token'), str) and len(hello['token']) == 64
                and hmac.compare_digest(hello['token'].encode('utf-8'), self.token.encode('ascii'))
                and hello.get('title') == self.title and hello.get('build') == self.build)


class Handler(socketserver.BaseRequestHandler):
    def handle(self):
        s = self.request; s.settimeout(TIMEOUT)
        room = self.server; peer = Peer(s); ident = None
        try:
            first = read_frame(s)
            if len(first) > 1024: return
            if not room.authorize(json.loads(first)): return
            with room.lock:
                if len(room.peers) >= 4: return
                ident = secrets.token_hex(8)
                # Acknowledge before publishing the peer to avoid early game data.
                peer.send(b'OK'); room.peers[ident] = peer
            while True:
                data = read_frame(s)
                with room.lock: targets = [(k,p) for k,p in room.peers.items() if k != ident]
                for key, target in targets:
                    try: target.send(data)
                    except OSError:
                        with room.lock:
                            if room.peers.get(key) is target: room.peers.pop(key, None)
                        try: target.sock.shutdown(socket.SHUT_RDWR)
                        except OSError: pass
        except (OSError, EOFError, ValueError, UnicodeError, RecursionError): pass
        finally:
            if ident is not None:
                with room.lock: room.peers.pop(ident, None)


def join(room, token=None, build=None, title=None):
    s = socket.create_connection(room.server_address, timeout=TIMEOUT)
    try:
        hello = {'v':1,'token':room.token if token is None else token,
                 'title':room.title if title is None else title,'build':room.build if build is None else build}
        send_frame(s, json.dumps(hello).encode())
        if read_frame(s) != b'OK': raise ValueError('Room rejected')
        return s
    except BaseException:
        s.close(); raise


def wait_peers(room, count):
    until = time.monotonic() + TIMEOUT
    while time.monotonic() < until:
        with room.lock:
            if len(room.peers) == count: return
        time.sleep(.005)
    raise RuntimeError('Room count did not settle')


def self_test(rounds=200):
    with Room('0000000000000000', '0'*32) as room:
        thread = threading.Thread(target=room.serve_forever, kwargs={'poll_interval':.01}, daemon=True); thread.start()
        try:
            for opts in ({'token':'0'*64}, {'build':'1'*32}):
                try: join(room, **opts).close()
                except (EOFError, OSError, ValueError): pass
                else: raise RuntimeError('Invalid peer accepted')
            samples=[]
            with join(room) as a:
                with join(room) as b:
                    for i in range(rounds):
                        data = struct.pack('!I',i)+b'x'*124
                        t=time.perf_counter_ns(); send_frame(a,data)
                        got=read_frame(b)
                        if got!=data: raise RuntimeError('Payload mismatch')
                        send_frame(b,got)
                        if read_frame(a)!=data: raise RuntimeError('Echo mismatch')
                        samples.append((time.perf_counter_ns()-t)/1e6)
                wait_peers(room,1)
                with join(room) as b:
                    send_frame(a,b'rejoin')
                    if read_frame(b)!=b'rejoin': raise RuntimeError('Reconnect failed')
            return {'scope':'loopback only; no game or iOS runtime', 'round_trips':rounds,
                    'payload_bytes':128,'median_ms':round(statistics.median(samples),3),
                    'p95_ms':round(sorted(samples)[max(0,(95*len(samples)+99)//100-1)],3),
                    'auth_rejection':True,'build_mismatch_rejection':True,'rejoin':True}
        finally: room.shutdown();thread.join(TIMEOUT)

if __name__=='__main__':
    if sys.argv[1:]!=['--self-test']: raise SystemExit('Use --self-test (loopback only)')
    print(json.dumps(self_test(),indent=2))
