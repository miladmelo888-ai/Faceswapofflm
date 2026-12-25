# Offline network-surface audit

Source inspected: `work/android/app/src/main` from `ff-android-source-clean.zip`.

## Outbound HTTP(S) paths found

- `ModelDownload.kt` uses `HttpURLConnection` and constructs URLs for `huggingface.co` and `hf-mirror.com`. It fetches model manifests and model files.
- `SettingsScreen.kt` has external browser links to project, license, and donation pages. These are user-initiated browser launches, not background requests from the app, but should be hidden or clearly unavailable in a strict offline build if the requirement is no internet use at all.
- No other app-source `HttpURLConnection`, OkHttp, Retrofit, or explicit HTTPS client was found by the static grep used for this audit.

## Socket/API paths found

- `ApiServer.kt` uses `ServerSocket` and can bind loopback or LAN depending on configuration.
- `ApiService.kt` builds a loopback URL for local API calls.
- `AndroidManifest.xml` declares `INTERNET` and `ACCESS_NETWORK_STATE`.

## Required strict-offline flavor behavior

1. Compile out or make unreachable the model downloader and remote manifest resolver. Replace them with a dedicated Storage Access Framework model-pack importer.
2. Pin a local manifest in the app with the expected file names, sizes, SHA-256 values, and per-model licence/source metadata. Reject missing, extra, or mismatched files before installation.
3. Disable the API server and API client in the strict-offline flavor, including loopback sockets, so no socket listener or client is created.
4. Remove `INTERNET` and `ACCESS_NETWORK_STATE` from the merged manifest for this flavor. Verify the merged manifest, not just the source manifest.
5. Search the final APK's DEX and native libraries for HTTP/socket references and audit any remaining references; static strings or unused libraries alone are not proof of a connection, so pair this with runtime testing while monitoring network traffic.
6. Test with airplane mode enabled and confirm import, model loading, photo processing, and video processing all work without any network access.

This audit is static source inspection, not a runtime proof. It does not yet make the app offline.
