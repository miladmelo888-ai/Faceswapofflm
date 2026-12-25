# Exynos-only ncnn native build patch

A source patch archive is available from the current ChatGPT conversation as `ff-android-exynos-ncnn-patch.zip`.

## Changes in the archive
- CMake omits `ffqnn.cpp` and `ffnn_qnn.cpp` when `FFNN_EXYNOS_ONLY=ON`.
- The dispatcher compiles without QNN headers/symbols and selects ncnn for `Backend::Auto`.
- QNN-only JNI diagnostics keep their Kotlin signatures but return ncnn/unknown results in this build.
- Gradle property `-PexynosOnly=true` skips QNN staging and passes the Exynos-only CMake definitions.

## Build command (after ncnn is staged)
From `work/android`:

```bash
./gradlew :app:assembleDebug -PexynosOnly=true
```

The build intentionally stops if `work/android/ncnn/lib/libncnn.a` is absent. Stage the ARM64 Android ncnn archive, generated headers, and all static dependencies using the project's `stage_ncnn.sh` workflow first.

## Verification performed
- Preprocessor directive nesting checked in modified CMake/C++ files.
- `ffnn.cpp` passes host `g++ -fsyntax-only` with `FFNN_EXYNOS_ONLY` enabled and without QNN headers.

## Not yet verified
- Full Android Gradle/CMake build (Android SDK/NDK and staged ncnn libraries are not present in this environment).
- JNI translation unit compile against Android NDK headers.
- APK manifest/network audit, offline model import, model licensing, and runtime tests on SM-G996B.
- No model weights or APK are included.
