import unittest, threading, http.client
from runtime import budget,hardware
from api import Handler,HTTPServer

class Tests(unittest.TestCase):
    def test_gqa(self):
        self.assertEqual(budget(1066,28,2,128,32768,5000)["kv"],224)
    def test_shrink(self):
        self.assertEqual(budget(1066,28,2,128,8192,4000)["context"],4096)
    def test_refuse(self):
        with self.assertRaises(MemoryError): budget(2048,32,8,128,8192,3000)
    def test_metadata(self):
        with self.assertRaises(ValueError): budget(1,0,1,1,512,5000)
    def test_hardware(self):
        self.assertGreater(hardware()["total"],0)
    def test_api(self):
        with HTTPServer(("127.0.0.1",0),Handler) as server:
            server.auth=b"Bearer test"
            for headers,status in [({},401),({"Origin":"https://example.org"},403),
                                   ({"Authorization":"Bearer test"},400)]:
                t=threading.Thread(target=server.handle_request)
                t.start()
                c=http.client.HTTPConnection(*server.server_address,timeout=3)
                c.request("POST","/chat",b"{}",headers)
                self.assertEqual(c.getresponse().status,status)
                c.close()
                t.join()
