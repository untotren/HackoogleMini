import gzip
from pathlib import Path
import shutil
import stat
import subprocess
import tempfile
import unittest

from build import build, check_elf, sha256


def unpack_newc(archive):
    """Independent reader: validate headers, lengths, metadata and trailer."""
    entries = {}
    offset = 0
    while offset < len(archive):
        header = archive[offset:offset + 110]
        assert len(header) == 110 and header[:6] == b"070701"
        values = [int(header[i:i+8], 16) for i in range(6, 110, 8)]
        _, mode, uid, gid, _, mtime, size, _, _, major, minor, name_len, _ = values
        offset += 110
        name = archive[offset:offset + name_len]
        assert name.endswith(b"\0") and len(name) == name_len
        offset = (offset + name_len + 3) & ~3
        data = archive[offset:offset + size]
        assert len(data) == size
        offset = (offset + size + 3) & ~3
        if name == b"TRAILER!!!\0":
            assert offset == len(archive) and size == 0
            return entries
        assert name not in entries and (uid, gid, mtime) == (0, 0, 0)
        entries[name[:-1].decode()] = (mode, major, minor, data)
    raise AssertionError("missing trailer")


@unittest.skipUnless(shutil.which("clang") and shutil.which("ld.lld"), "clang and lld required")
class BuildTest(unittest.TestCase):
    def test_arm_reproducible_and_archive_valid(self):
        with tempfile.TemporaryDirectory() as tmp:
            a, b = Path(tmp) / "a", Path(tmp) / "b"
            m1, m2 = build("armv7", a), build("armv7", b)
            self.assertEqual(m1, m2)
            packed = (a / "initramfs.cpio.gz").read_bytes()
            self.assertEqual(packed, (b / "initramfs.cpio.gz").read_bytes())
            self.assertEqual(sha256(packed), m1["initramfs_sha256"])
            entries = unpack_newc(gzip.decompress(packed))
            self.assertEqual(set(entries), {"init", "dev", "dev/console"})
            self.assertEqual(entries["dev/console"][:3], (stat.S_IFCHR | 0o600, 5, 1))
            self.assertEqual(entries["dev"][0], stat.S_IFDIR | 0o755)
            self.assertEqual(entries["init"][0], stat.S_IFREG | 0o755)
            self.assertEqual(entries["init"][3], (a / "init").read_bytes())
            self.assertEqual(sha256(entries["init"][3]), m1["init_sha256"])
            check_elf(entries["init"][3], "armv7")
            with self.assertRaises(ValueError):
                check_elf(entries["init"][3], "x86_64")
            with self.assertRaises(ValueError):
                check_elf(entries["init"][3][:51], "armv7")

    def test_native_smoke(self):
        import platform
        if platform.machine() != "x86_64":
            self.skipTest("requires x86_64 Linux")
        with tempfile.TemporaryDirectory() as tmp:
            build("x86_64", tmp)
            r = subprocess.run([str(Path(tmp) / "init")], capture_output=True, timeout=5, check=True)
            self.assertEqual(r.stdout, b"reference-init: userspace smoke test OK\n")
            self.assertEqual(r.stderr, b"")

    def test_arm_userspace_if_emulator_available(self):
        qemu = shutil.which("qemu-arm")
        if not qemu:
            self.skipTest("qemu-arm unavailable")
        with tempfile.TemporaryDirectory() as tmp:
            build("armv7", tmp)
            r = subprocess.run([qemu, str(Path(tmp) / "init")], capture_output=True, timeout=5, check=True)
            self.assertEqual(r.stdout, b"reference-init: userspace smoke test OK\n")
            self.assertEqual(r.stderr, b"")


if __name__ == "__main__":
    unittest.main()
