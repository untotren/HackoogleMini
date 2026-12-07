#!/usr/bin/env python3
"""Verify the reference init reaches PID 1 on a generic ARM virtual machine."""
import argparse
import os
from pathlib import Path
import selectors
import subprocess
import time

MARKER = b"reference-init: PID 1 reached\n"


def observe(command, log_path, timeout=90):
    """Capture serial output until the exact boot marker, failure, or deadline."""
    deadline = time.monotonic() + timeout
    with open(log_path, "wb") as log, subprocess.Popen(
        command, stdout=subprocess.PIPE, stderr=subprocess.STDOUT
    ) as proc, selectors.DefaultSelector() as sel:
        sel.register(proc.stdout, selectors.EVENT_READ)
        tail = b""
        try:
            while (remaining := deadline - time.monotonic()) > 0:
                if not sel.select(remaining):
                    break
                chunk = os.read(proc.stdout.fileno(), 8192)
                if not chunk:
                    raise RuntimeError("emulator exited before the PID 1 marker")
                log.write(chunk)
                log.flush()
                # QEMU serial consoles may translate LF to CRLF.
                data = (tail + chunk).replace(b"\r\n", b"\n")
                if MARKER in data:
                    return
                tail = (tail + chunk)[-(len(MARKER) + 1):]
            raise TimeoutError("no PID 1 marker before boot deadline")
        finally:
            if proc.poll() is None:
                proc.terminate()
                try:
                    proc.wait(timeout=3)
                except subprocess.TimeoutExpired:
                    proc.kill()
                    proc.wait()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--kernel", required=True, type=Path)
    parser.add_argument("--initramfs", required=True, type=Path)
    parser.add_argument("--log", required=True, type=Path)
    parser.add_argument("--timeout", type=float, default=90)
    args = parser.parse_args()
    for path in (args.kernel, args.initramfs):
        if not path.is_file():
            parser.error(f"missing file: {path}")
    if args.timeout <= 0:
        parser.error("timeout must be positive")
    observe(["qemu-system-arm", "-machine", "virt", "-cpu", "cortex-a15",
             "-m", "256", "-nographic", "-monitor", "none", "-no-reboot",
             "-kernel", str(args.kernel), "-initrd", str(args.initramfs),
             "-append", "console=ttyAMA0 rdinit=/init panic=-1"],
            args.log, args.timeout)
    print("PASS: generic ARM virtual machine reached reference PID 1")


if __name__ == "__main__":
    main()
