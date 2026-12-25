# Exynos JNI / QNN coupling audit (2026-12-25)

This audit is based on the actual source archive at `work/android/app/src/main/cpp/`.

## Important precision

The core inference seam already exists: `ffpipe.cpp` calls `ffnn`, and `ffnn.cpp` can dispatch to ncnn. The direct QNN coupling in `ffjni.cpp` is concentrated in hardware-diagnostic / model-variant JNI methods, not every face-swap operation. It is still a compile-time blocker for a QNN-free build because the file includes `ffqnn.h` and directly calls QNN APIs.

Direct QNN diagnostic call sites in `ffjni.cpp`:

- `NativePipe_probeTier`: QNN init and tier selection.
- `NativePipe_probeTierChain`: uses the seam for ncnn detection, then directly calls QNN for its fallback chain.
- `NativePipe_probeFp16`: QNN-only FP16 canary.
- `NativePipe_probeDeviceInfo`: reports ncnn runtime first, then directly probes QNN hardware fields.
- The file includes `ffqnn.h` unconditionally.

## Required Exynos compile behavior

For an Exynos-only flavor, these methods must remain JNI-compatible with the Kotlin declarations while never calling QNN:

- `probeTier` should return the ncnn variant label (or a clear unsupported marker consistent with the Kotlin caller).
- `probeTierChain` should return the ncnn chain `ncnn` after initializing the ncnn backend, without entering QNN fallback.
- `probeFp16` should return `unknown` (not `no`) because the QNN HTP canary is inapplicable.
- `probeDeviceInfo` should return an explicit ncnn backend description and omit QNN-only fields; it must not report a failed QNN probe as a device failure.
- QNN-only helpers/includes and QNN sources must be excluded from the Exynos native target.

## Dispatcher changes required

`ffnn.cpp` currently includes `ffqnn.h`, declares QNN functions, initializes `Backend::Qnn`, and routes handle operations through `ffqnn::release/execute/outputShapes/... `. The Exynos-only compile must guard all QNN declarations and branches with a single build definition (for example `FFNN_EXYNOS_ONLY`) and make `Backend::Auto` select ncnn directly. An explicit QNN request must fail with a clear error rather than reference missing symbols.

The same guard must cover the JNI diagnostic call sites above. Merely removing `ffqnn.cpp` and `ffnn_qnn.cpp` from CMake is insufficient.

## Gradle / CMake build split

The current Gradle file attaches `qnnStage` to `preBuild` unconditionally. The Exynos flavor must not depend on that task and must pass both `-DFFNN_EXYNOS_ONLY=ON` and `-DFF_NCNN=ON`. CMake must then build the QNN-free source list and link the staged ARM64 ncnn archive and its static dependencies.

The source archive's current CMake target always lists `ffqnn.cpp` and `ffnn_qnn.cpp`; the current Gradle file also requires QNN staging before every preBuild. Both need coordinated edits.

## Verification gate

Do not call this port complete until all of the following pass:

1. CMake configure/build for `arm64-v8a` with no QNN SDK or QNN headers present.
2. JNI/Kotlin method signature parity for the diagnostic methods.
3. APK inspection confirms no QNN shared libraries and includes the intended ncnn native runtime.
4. Merged manifest and runtime audit confirm no outbound network or LAN API exposure in the offline flavor.
5. Device tests on the actual SM-G996B: model import/hash validation, model load, photo swap, video swap, and stability/thermal checks.

This is an audit and implementation specification, not a successful native build. No APK is produced by this document.
