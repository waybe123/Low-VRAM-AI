import hashlib
from pathlib import Path
import tempfile
import threading
import unittest
from unittest.mock import patch
import installer
import library


class DownloadTests(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root=Path(tmp.name)
        self.payload=b"test data"
        self.rec=dict(file=installer.STARTER,size=len(self.payload),
                      sha=hashlib.sha256(self.payload).hexdigest())
        manifest=patch.dict(library.CATALOG["qwen"],files=[self.rec])
        manifest.start()
        self.addCleanup(manifest.stop)

    def test_shared_layout(self):
        for folder in (self.root/"weights"/"qwen",self.root):
            folder.mkdir(parents=True,exist_ok=True)
            dest=folder/installer.STARTER
            dest.write_bytes(self.payload)
            with patch("urllib.request.urlopen") as net:
                self.assertEqual(installer.starter(self.root),dest)
                self.assertEqual(library.acquire("qwen",self.root)["Chat"],str(dest))
                self.assertEqual(library.pending("qwen",self.root),0)
                net.assert_not_called()

    def test_partial_budget(self):
        (self.root/(installer.STARTER+".partial")).write_bytes(self.payload[:3])
        self.assertEqual(library.pending("qwen",self.root),len(self.payload)-3)

    def test_retry_limit(self):
        with patch("library._transfer",side_effect=TimeoutError) as net,patch("time.sleep") as delay:
            with self.assertRaises(TimeoutError):
                library.transfer("",self.rec,self.root,lambda _:None)
            self.assertEqual(net.call_count,3)
            self.assertEqual(delay.call_count,2)

    def test_cancel_backoff(self):
        stop=threading.Event()
        with patch("library._transfer",side_effect=TimeoutError) as net:
            with self.assertRaises(InterruptedError):
                library.transfer("",self.rec,self.root,lambda _:stop.set(),stop)
            self.assertEqual(net.call_count,1)

    def test_bad_checksum_no_retry(self):
        with patch("library._transfer",side_effect=ValueError) as net:
            with self.assertRaises(ValueError):
                library.transfer("",self.rec,self.root)
            self.assertEqual(net.call_count,1)
