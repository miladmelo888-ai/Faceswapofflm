#!/usr/bin/env python3
"""Fail the Exynos CI build if the APK is missing its ARM64 runtime or ships model weights."""
from pathlib import Path
import struct
import sys
import zipfile

if len(sys.argv) != 2:
    raise SystemExit("usage: verify_exynos_apk.py <apk>")
apk = Path(sys.argv[1])
if not apk.is_file():
    raise SystemExit(f"APK not found: {apk}")

with zipfile.ZipFile(apk) as z:
    names = set(z.namelist())
    required = {
        "AndroidManifest.xml",
        "classes.dex",
        "lib/arm64-v8a/libffnative.so",
    }
    missing = sorted(required - names)
    if missing:
        raise SystemExit("APK is missing required entries: " + ", ".join(missing))

    native = z.read("lib/arm64-v8a/libffnative.so")
    if len(native) < 64 or native[:4] != bytes((0x7f, 0x45, 0x4c, 0x46)):
        raise SystemExit("libffnative.so is not a valid ELF shared library")
    elf_class, endian = native[4], native[5]
    if elf_class != 2 or endian != 1:
        raise SystemExit("libffnative.so must be 64-bit little-endian ELF")
    machine = struct.unpack_from("<H", native, 18)[0]
    if machine != 183:
        raise SystemExit(f"libffnative.so has ELF machine {machine}, expected AArch64 (183)")

    model_files = sorted(
        n for n in names
        if n.lower().endswith((".onnx", ".ncnn.param", ".ncnn.bin"))
    )
    if model_files:
        raise SystemExit(
            "Model weights must be downloaded/imported separately (licence-aware): "
            + ", ".join(model_files[:10])
        )

    qnn_files = sorted(
        n for n in names
        if "qnn" in n.lower() or "hexagon" in n.lower()
    )
    if qnn_files:
        raise SystemExit("Exynos-only APK unexpectedly contains QNN/Hexagon files: "
                         + ", ".join(qnn_files[:10]))

    dex = [n for n in names if n.startswith("classes") and n.endswith(".dex")]
    if not dex:
        raise SystemExit("APK contains no DEX bytecode")

    # Require the local model-pack importer in addition to the native runtime.
    dex_bytes = b"".join(z.read(name) for name in sorted(dex))
    if b"LocalModelPackImporter" not in dex_bytes:
        raise SystemExit("APK is missing the local model-pack importer")
    if b"Import model pack" not in dex_bytes:
        raise SystemExit("APK is missing the model-pack import UI")

print(f"APK verification passed: {apk.name}")
print(f"  size: {apk.stat().st_size:,} bytes")
print("  native runtime: arm64-v8a / AArch64")
print(f"  DEX files: {len(dex)}")
print("  model weights: external (not redistributed in APK)")
print("  QNN/Hexagon payloads: absent")
print("  local model-pack importer/UI: present")
