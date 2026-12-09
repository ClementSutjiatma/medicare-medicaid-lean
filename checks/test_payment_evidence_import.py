"""Import a publisher download without changing its availability history."""
from pathlib import Path
import hashlib
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from payment_evidence import capture


class PublisherDownload(unittest.TestCase):
    def test_verified_import_keeps_receipt_separate_from_acquisition(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            archive = root / "cache"
            archive.mkdir()
            raw = b"example publisher bytes"
            digest = hashlib.sha256(raw).hexdigest()
            source = dict(id="test", sha256=digest, url="https://example.org/Q1.zip",
                          license_url="https://example.org/terms")
            with patch("payment_evidence.subprocess.run") as fetch:
                with self.assertRaisesRegex(ValueError, "from-downloads"):
                    capture(source, archive, False)
                path = root / "Q1.zip"
                path.write_bytes(b"different edition")
                with self.assertRaisesRegex(ValueError, "Expected SHA-256"):
                    capture(source, archive, False, root)
                self.assertEqual(list(archive.iterdir()), [])
                path.write_bytes(raw)
                receipt = capture(source, archive, False, root)
                self.assertEqual((archive / digest).read_bytes(), raw)
                self.assertEqual(receipt["imported_filename"], path.name)
                self.assertIsNotNone(receipt["imported_at_utc"])
                self.assertIsNone(receipt["acquired_at_utc"])
                self.assertNotIn("imported_at_utc", capture(source, archive, True))
                fetch.assert_not_called()
