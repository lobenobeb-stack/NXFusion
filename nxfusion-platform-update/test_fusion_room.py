import socket, struct, threading, unittest
import fusion_room as f

class RoomTests(unittest.TestCase):
    def setUp(self):
        self.room=f.Room('0000000000000000','0'*32)
        self.thread=threading.Thread(target=self.room.serve_forever,kwargs={'poll_interval':.01},daemon=True);self.thread.start()
    def tearDown(self):
        self.room.shutdown();self.room.server_close();self.thread.join(3)
    def test_loopback(self): self.assertEqual(self.room.server_address[0],'127.0.0.1')
    def test_token(self):
        with self.assertRaises((EOFError,OSError,ValueError)): f.join(self.room,token='x'*64)
    def test_title(self):
        with self.assertRaises((EOFError,OSError,ValueError)): f.join(self.room,title='0000000000000001')
    def test_build(self):
        with self.assertRaises((EOFError,OSError,ValueError)): f.join(self.room,build='f'*32)
    def test_oversized(self):
        with socket.create_connection(self.room.server_address,timeout=3) as s:
            s.sendall(struct.pack('!I',f.MAX_FRAME+1))
            with self.assertRaises((EOFError,OSError)): f.read_frame(s)
    def test_reconnect_and_binary_payload(self):
        with f.join(self.room) as a:
            for _ in range(2):
                with f.join(self.room) as b:
                    data=bytes(range(256))*256
                    f.send_frame(a,data);self.assertEqual(f.read_frame(b),data)
                f.wait_peers(self.room,1)
    def test_capacity(self):
        peers=[f.join(self.room) for _ in range(4)]
        try:
            with self.assertRaises((EOFError,OSError,ValueError)): f.join(self.room)
        finally:
            for p in peers:p.close()
    def test_self_test(self):
        r=f.self_test(20);self.assertEqual(r['round_trips'],20);self.assertTrue(r['rejoin'])
