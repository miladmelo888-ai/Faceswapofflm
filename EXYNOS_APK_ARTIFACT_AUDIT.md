# Exynos APK artifact audit

Date: 2026-12-25  
Workflow run: [51821326176](https://github.com/miladmelo888-ai/Faceswapofflm/actions/runs/51821326176)  
Branch: `work/exynos-offline-port`  
Artifact: `ff-android-exynos-ncnn-debug` (artifact ID `17861354892`)

## Verified build result

- GitHub Actions job completed with conclusion `success`.
- ncnn ARM64 Android build completed successfully (Vulkan + CPU configuration).
- ncnn static libraries were staged into the Android project.
- Gradle task `:app:assembleDebug -PexynosOnly=true` completed with `BUILD SUCCESSFUL`.
- APK uploaded successfully as the workflow artifact.

## APK inspection

- APK: `ff-android-0.9.44-debug.apk`
- APK size: 53,530,863 bytes
- APK SHA-256: `0255069390f15c5f5c797560ee66cd0f542148aa48a0b20a4f117f1b8b7a7801`
- Contains `lib/arm64-v8a/libffnative.so` (87,044,376 bytes uncompressed), plus `libc++_shared.so`.
- No FaceSwap model weights (`.param`, model `.bin`, or `.onnx`) were found in the APK. Only the two small QNN canary test assets are present.
- DEX string scan found references to `huggingface.co`, `hf-mirror.com`, `HttpURLConnection`, `ServerSocket`, and `127.0.0.1` in `classes3.dex`. This confirms relevant code remains packaged; it does not alone prove those code paths execute.
- The binary Android manifest was not decoded in this pass; merged-manifest permission status remains to be checked with Android build tools.

## Current conclusion

This is a successful **Exynos ncnn debug build**, not a finished offline FaceSwap app. It has no model pack, has not been installed or run on an SM-G996B, and has not passed a strict-offline runtime test.

## Required next work

1. Decode and inspect the merged manifest; trace the exact model-download and API server/client call sites in the source archive.
2. Implement a strict-offline source variant: local Storage Access Framework model-pack import, pinned per-file size/SHA-256 verification, and no downloader, remote manifest lookup, API client, or API server.
3. Remove network permissions only after all outbound and socket paths are disabled in the strict-offline variant.
4. Rebuild, inspect the APK/DEX/manifest, then install and test on the target Galaxy S21+ with airplane mode enabled.
5. Resolve each model's individual licence before selecting or packaging any model weights. Do not upload mixed-license model weights to the public repository.

## Artifact integrity

The uploaded GitHub Actions ZIP artifact digest is:
`sha256:d1c1d5ee100a5d6dfcc065bef80863008e9d00584855d3f3d5e8b50ce25a4a0c`.
