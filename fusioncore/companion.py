"""Short-lived TLS listener for a paired phone. Only fixed actions and status codes cross the wire."""
import base64
from datetime import datetime, timedelta, timezone
from http.server import BaseHTTPRequestHandler, HTTPServer
import ipaddress
import json
from pathlib import Path
import secrets
import ssl
import sys
import tempfile
import threading
import time

from .network import local_peers


def tls(address):
    from cryptography import x509
    from cryptography.hazmat.primitives import hashes, serialization
    from cryptography.hazmat.primitives.asymmetric import ec
    key = ec.generate_private_key(ec.SECP256R1())
    name = x509.Name([x509.NameAttribute(x509.NameOID.COMMON_NAME, 'NXFusion Studio')])
    now = datetime.now(timezone.utc)
    cert = (x509.CertificateBuilder().subject_name(name).issuer_name(name).public_key(key.public_key())
            .serial_number(x509.random_serial_number()).not_valid_before(now - timedelta(minutes=5))
            .not_valid_after(now + timedelta(minutes=35))
            .add_extension(x509.SubjectAlternativeName([x509.IPAddress(ipaddress.IPv4Address(address))]), False)
            .add_extension(x509.ExtendedKeyUsage([x509.oid.ExtendedKeyUsageOID.SERVER_AUTH]), False)
            .add_extension(x509.BasicConstraints(ca=False, path_length=None), True)
            .sign(key, hashes.SHA256()))
    context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    context.minimum_version = ssl.TLSVersion.TLSv1_2
    with tempfile.TemporaryDirectory() as folder:
        p = Path(folder) / 'studio.pem'
        p.write_bytes(cert.public_bytes(serialization.Encoding.PEM) +
                      key.private_bytes(serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8,
                                        serialization.NoEncryption()))
        context.load_cert_chain(p)
    return context, base64.b64encode(cert.fingerprint(hashes.SHA256())).decode()


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def handle_request(self):
        server = self.server
        auth = self.headers.get_all('Authorization', [])
        if (len(auth) != 1 or not secrets.compare_digest(auth[0].encode(), b'Bearer ' + server.token.encode())
                or not server.active()):
            return self.send_error(403)
        if self.headers.get('Transfer-Encoding') or self.headers.get('Content-Length', '0') != '0':
            return self.send_error(400)
        if self.command == 'GET' and self.path == '/v1/status':
            code = 200
        elif self.command == 'POST' and self.path == '/v1/build':
            code = server.request_build()
        else:
            return self.send_error(404)
        body = json.dumps(dict(state=server.state, platform=server.platform)).encode()
        self.send_response(code)
        self.send_header('Content-Type', 'application/json')
        self.send_header('Cache-Control', 'no-store')
        self.send_header('Content-Length', str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    do_GET = do_POST = handle_request


class Companion(HTTPServer):
    allow_reuse_address = False
    timeout = 0.25

    def __init__(self, address, events):
        if address != '127.0.0.1' and local_peers(address) != [address]:
            raise ValueError('Select a single private IPv4 address on this computer.')
        self.platform = {'win32': 'Windows', 'darwin': 'macOS'}.get(sys.platform, 'Linux')
        self.context, fingerprint = tls(address)
        self.token = secrets.token_urlsafe(24)
        self.events = events
        self.state = 'idle'
        self.lock = threading.Lock()
        self.last_request = -float('inf')
        self.expiry = time.monotonic() + 1800
        self.stopped = threading.Event()
        super().__init__((address, 0), Handler, bind_and_activate=False)
        try:
            self.server_bind()
            self.server_activate()
            self.pairing = f'{address}:{self.server_port} {fingerprint} {self.token}'
            self.worker = threading.Thread(target=self._serve, daemon=True)
            self.worker.start()
        except BaseException:
            self.server_close()
            raise

    def active(self):
        return not self.stopped.is_set() and time.monotonic() < self.expiry

    def request_build(self):
        with self.lock:
            now = time.monotonic()
            if self.state in ('awaiting', 'working') or now - self.last_request < 10:
                return 409
            self.last_request = now
            self.state = 'awaiting'
            self.events.put(('phone', self))
            return 202

    def set_state(self, state):
        if state not in ('idle', 'working', 'complete', 'declined', 'failed'):
            raise ValueError('Invalid build state')
        with self.lock:
            self.state = state

    def get_request(self):
        raw, peer = self.socket.accept()
        try:
            raw.settimeout(3)
            return self.context.wrap_socket(raw, server_side=True), peer
        except BaseException:
            raw.close()
            raise

    def handle_error(self, request, client_address):
        # Do not echo requests, authentication fields or network errors into Studio logs.
        pass

    def _serve(self):
        try:
            while self.active():
                self.handle_request()
        finally:
            self.server_close()
            self.stopped.set()
            self.events.put(('disconnected', self))

    def stop(self):
        self.stopped.set()
