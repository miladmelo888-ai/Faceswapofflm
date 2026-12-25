# JNI / QNN coupling audit (2026-12-25)

This follow-up corrects an important simplification in the initial Exynos port checklist.

## Finding: the QNN dependency is not confined to the native dispatcher

The Android JNI bridge `app/src/main/cpp/ffjni.cpp` calls the QNN API directly in several exported JNI methods, including QNN initialization, tier probing, FP16 canary checks, and device diagnostics. The calls include:

- `ffqnn::init(...)`
- `ffqnn::pickTier(...)`
- `ffqnn::deviceInfo()`
- `ffqnn::tierChain(...)`
- `ffqnn::fp16Canary(...)`
- `ffqnn::lastError()`

Therefore, simply excluding `ffqnn.cpp` / `ffnn_qnn.cpp` from CMake or adding an ncnn-only switch in `ffnn.cpp` will NOT produce a valid Exynos build. The JNI surface must be refactored behind the existing `ffnn` backend seam, or QNN-only JNI entry points must compile to explicit, safe "unsupported on this build" responses.

## Safe implementation order

1. Inventory every JNI declaration in Kotlin and matching `Java_...` implementation in `ffjni.cpp`; keep signatures unchanged.
2. Move runtime selection, device info, variant selection, and model probing to backend-neutral `ffnn` functions.
3. Keep QNN-specific diagnostics behind `#ifndef FFNN_EXYNOS_ONLY`; return clear unsupported status for Exynos rather than fake QNN results.
4. Add `FFNN_EXYNOS_ONLY` CMake option. In this flavor, compile `ffnn_ncnn.cpp`, omit `ffqnn.cpp` and `ffnn_qnn.cpp`, and compile the dispatcher without QNN references.
5. Add a Gradle product flavor that skips the QNN staging task and passes `-DFFNN_EXYNOS_ONLY=ON` plus `-DFF_NCNN=ON`.
6. Add offline model import and a pinned local SHA-256 manifest before disabling network permissions. Do not remove the existing download UI until the offline import UI replaces it.
7. Build, inspect merged manifest and APK native libraries, then run tests on the actual SM-G996B.

## Why no APK is claimed yet

The current source has no staged ncnn static libraries, no ncnn model weights, and the JNI bridge is still coupled directly to QNN. A workflow that only sets `FF_NCNN=ON` would still fail or produce an invalid Exynos runtime. This audit intentionally blocks that false-green path.
