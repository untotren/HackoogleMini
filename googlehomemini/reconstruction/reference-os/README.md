# Reference Linux userspace

This is a standalone, console-only initramfs for generic ARMv7 or x86-64 Linux development environments. It is **not** a Google Home Mini firmware image, a bootloader modification, or an ADB implementation. It does not change the stock device or expose a network service.

## Build and test

Prerequisites: Python 3, Clang, and LLD. Optional: QEMU user-mode emulator (`qemu-arm`).

```sh
python3 build.py --target armv7 --output /tmp/reference-armv7
python3 -m unittest -v
```

The output directory contains the static ELF `init`, `initramfs.cpio.gz`, and `manifest.json` with SHA-256 checksums. The initramfs is reproducible when built with the same toolchain. It includes `/dev/console` and a minimal `/init`. On a compatible Linux kernel, the intended boot marker is `reference-init: PID 1 reached`. The reference init has no interactive shell, network service, flash operations, or device-specific configuration. Running it as an ordinary executable instead prints the userspace smoke-test marker and exits.

## Verification and limits

- Tests check ARM ELF format, static linkage, deterministic archives, archive entries, and native x86-64 execution. The ARM execution test is skipped if `qemu-arm` is unavailable.
- Neither ARM kernel boot nor Google Home Mini hardware boot has been demonstrated. A compatible kernel, device tree, drivers, and a supported way to boot a user-controlled image are separate requirements.
- For a developer-controlled Android image on supported hardware, wireless ADB should use the platform's authenticated developer debugging interface. No changes to stock firmware or authentication are implemented here.

Do not flash this archive to a device: it is not a board-specific boot or update image.
