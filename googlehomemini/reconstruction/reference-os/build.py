#!/usr/bin/env python3
"""Build a deterministic, console-only Linux initramfs for a reference target."""
import argparse
import gzip
import hashlib
import io
import json
from pathlib import Path
import stat
import struct
import subprocess
import tempfile

HERE = Path(__file__).resolve().parent
TARGETS = {"armv7": ("armv7a-linux-gnueabi", 40, 1),
           "x86_64": ("x86_64-linux-gnu", 62, 2)}


def check_elf(data, target):
    _, machine, elf_class = TARGETS[target]
    if (len(data) < (52 if elf_class == 1 else 64) or data[:4] != b"\x7fELF"
            or data[4:7] != bytes([elf_class, 1, 1])):
        raise ValueError("not the expected little-endian ELF")
    kind, actual_machine = struct.unpack_from("<HH", data, 16)
    if (kind, actual_machine) != (2, machine):
        raise ValueError("not an executable for the expected architecture")
    if elf_class == 1:
        entry, phoff = struct.unpack_from("<II", data, 24)
        phentsize, phnum = struct.unpack_from("<HH", data, 42)
        expected_size = 32
    else:
        entry, phoff = struct.unpack_from("<QQ", data, 24)
        phentsize, phnum = struct.unpack_from("<HH", data, 54)
        expected_size = 56
    if not entry or not phnum or phentsize != expected_size or phoff + phnum * phentsize > len(data):
        raise ValueError("invalid program header table")
    types = [struct.unpack_from("<I", data, phoff + i * phentsize)[0] for i in range(phnum)]
    if 1 not in types or 2 in types or 3 in types:
        raise ValueError("init must be statically linked with no interpreter")


def newc(entries):
    out = io.BytesIO()
    def pad():
        out.write(b"\0" * (-out.tell() % 4))
    for ino, (name, mode, data, major, minor) in enumerate(
            [*entries, ("TRAILER!!!", 0, b"", 0, 0)], 1):
        name_bytes = name.encode("ascii") + b"\0"
        fields = (ino, mode, 0, 0, 2 if stat.S_ISDIR(mode) else 1, 0,
                  len(data), 0, 0, major, minor, len(name_bytes), 0)
        out.write(b"070701" + b"".join(f"{v:08x}".encode() for v in fields))
        out.write(name_bytes)
        pad()
        out.write(data)
        pad()
    return out.getvalue()


def sha256(data):
    return hashlib.sha256(data).hexdigest()


def build(target, output, compiler="clang"):
    output = Path(output)
    triple, _, _ = TARGETS[target]
    with tempfile.TemporaryDirectory() as tmp:
        elf = Path(tmp) / "init"
        subprocess.run([compiler, f"--target={triple}", "-fuse-ld=lld", "-Os",
                        "-ffreestanding", "-fno-stack-protector", "-fno-pic", "-fno-pie",
                        "-nostdlib", "-static", "-Wl,-e,_start", "-Wl,--build-id=none",
                        "-Wl,--strip-all", str(HERE / "init.c"), "-o", str(elf)], check=True)
        binary = elf.read_bytes()
    check_elf(binary, target)
    entries = [("dev", stat.S_IFDIR | 0o755, b"", 0, 0),
               ("dev/console", stat.S_IFCHR | 0o600, b"", 5, 1),
               ("init", stat.S_IFREG | 0o755, binary, 0, 0)]
    archive = newc(entries)
    buffer = io.BytesIO()
    with gzip.GzipFile(filename="", fileobj=buffer, mode="wb", mtime=0) as compressed:
        compressed.write(archive)
    packed = buffer.getvalue()
    output.mkdir(parents=True, exist_ok=True)
    (output / "init").write_bytes(binary)
    (output / "init").chmod(0o755)
    (output / "initramfs.cpio.gz").write_bytes(packed)
    manifest = {"target": target, "init_sha256": sha256(binary),
                "initramfs_sha256": sha256(packed), "bytes": len(packed)}
    (output / "manifest.json").write_text(json.dumps(manifest, indent=2, sort_keys=True) + "\n")
    return manifest


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--target", choices=TARGETS, default="armv7")
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--compiler", default="clang")
    args = parser.parse_args()
    print(json.dumps(build(args.target, args.output, args.compiler), indent=2))
