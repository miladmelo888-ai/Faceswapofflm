# Exynos 2100 / Galaxy S21+ build status

This document records the verified state of the supplied source archive for the SM-G996B (Exynos 2100).

## What is already present

- The Kotlin model inventory already recognizes the `ncnn` backend and maps the required model names to exact `.ncnn.param` / `.ncnn.bin` filename pairs.
- `ffnn_ncnn.cpp` is already part of the native backend design; `ffnn.cpp` can dispatch to it when `FF_NCNN` is enabled.
- The model downloader already understands the hosted `ncnn_preview` manifest block and flattens files from the hosted `ncnn/` directory into the app's model directory.
- The ncnn model set published for this app is approximately 604.1 MB.

## Why this is not yet an offline Exynos APK

1. The supplied source archive contains no ncnn model weights and no staged ncnn static libraries / generated headers.
2. The Android Gradle build currently makes QNN staging a prerequisite of `preBuild`. QNN is Qualcomm-specific and is not the runtime for Exynos 2100.
3. The native dispatcher still compiles QNN sources and links the QNN seam. A true Exynos-only build needs a deliberate ncnn-only compile configuration, not merely setting `FF_NCNN=ON`.
4. The app's current model acquisition path reads a remote manifest and downloads files. The inspected source does not yet provide a model-pack import flow (the OpenDocument pickers found in MainActivity are for user media, not model weights). A fully offline release needs a dedicated model import/preload path with pinned SHA-256 checks. The manifest's INTERNET permission is also used by an optional API server that can bind to 0.0.0.0 when LAN access is enabled; therefore removing the downloader alone is insufficient. The offline flavor must disable/remove the LAN API service (and decide whether loopback API is also removed) before removing network permissions.
5. The supplied archive does not include an APK. No build or on-device test has been completed.

## Model source and licensing

The matching model set is `AbrahamPJ/facefusion-mobile-models` on Hugging Face. Its model card identifies the ncnn set as the set for non-Qualcomm devices and publishes the file manifest with byte sizes and SHA-256 hashes.

The model set has mixed per-model terms. The current published model card lists YOLOFace as GPL-3.0; ArcFace and InSwapper as Non-Commercial; Hyperswap 1a as ResearchRAIL; GPEN and Wav2Lip as Non-Commercial; 2DFAN4 as MIT; NSFW-2 as Apache-2.0; and LivePortrait assets as MIT. The upstream FaceFusion assets also carry OpenRAIL-AS use restrictions. These terms are not interchangeable: in particular, a ResearchRAIL restriction is not the same as a general non-commercial licence. Do not redistribute or bundle the whole pack as though it had one permissive licence. Check the exact file and upstream licence before including any weight. Personal/non-commercial intent does not automatically override additional restrictions.

## Required engineering sequence

1. Add an Exynos build flavor that compiles and dispatches ncnn without requiring QNN headers, SDK staging, or QNN runtime libraries.
2. Build ncnn and its Android ARM64 dependencies reproducibly for the app's pinned NDK/CMake versions.
3. Add a dedicated local model-pack import flow (or a verified preloaded pack), checking every file against a pinned manifest before moving it into the app-owned model directory. The existing OpenDocument flows select photos/videos; they are not model importers.
4. Ensure the Exynos runtime selects ncnn directly and never probes or initializes QNN.
5. Remove or compile out remote manifest/download features and disable the optional LAN API server for the offline flavor. If all socket-based API access is removed, then remove INTERNET / ACCESS_NETWORK_STATE permissions; if loopback API is retained, verify Android's permission requirements and guarantee it cannot bind to LAN or make outbound requests.
6. Build the APK in CI, inspect the merged manifest and APK contents, then test installation, model loading, photo swapping, and video swapping on an SM-G996B.

## Verification boundary

This is a source audit, not a successful build. Exynos performance, Vulkan behavior, memory use, thermal stability, and output quality remain unverified until tested on the target phone.
