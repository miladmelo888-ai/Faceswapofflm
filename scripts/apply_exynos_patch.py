#!/usr/bin/env python3
"""Apply the Exynos-only ncnn build changes to an extracted ff-android source tree."""
from pathlib import Path
import sys

root = Path(sys.argv[1] if len(sys.argv) > 1 else ".").resolve()
android = root / "work/android"
cpp = android / "app/src/main/cpp"

def edit(path, pairs):
    s = path.read_text(encoding="utf-8")
    for old, new in pairs:
        count = s.count(old)
        if count != 1:
            raise SystemExit(f"{path}: expected one occurrence, found {count}: {old[:90]!r}")
        s = s.replace(old, new, 1)
    path.write_text(s, encoding="utf-8")

edit(cpp / "CMakeLists.txt", [
("""project(ffnative)

# The same four objects""", """project(ffnative)

option(FFNN_EXYNOS_ONLY "Build ncnn-only runtime without Qualcomm QNN SDK" OFF)
option(FF_NCNN "Link the ncnn backend for non-Qualcomm parts" OFF)
if(FFNN_EXYNOS_ONLY AND NOT FF_NCNN)
    message(FATAL_ERROR "FFNN_EXYNOS_ONLY requires FF_NCNN=ON")
endif()

# The same four objects"""),
("""add_library(ffnative SHARED ffjni.cpp ffpipe.cpp ffcv.cpp ffqnn.cpp
                            ffnn.cpp ffnn_qnn.cpp ffaudio.cpp ffportrait.cpp)""", """set(FFNATIVE_SOURCES ffjni.cpp ffpipe.cpp ffcv.cpp ffnn.cpp ffaudio.cpp ffportrait.cpp)
if(NOT FFNN_EXYNOS_ONLY)
    list(APPEND FFNATIVE_SOURCES ffqnn.cpp ffnn_qnn.cpp)
endif()
add_library(ffnative SHARED ${FFNATIVE_SOURCES})"""),
("""target_include_directories(ffnative PRIVATE
    ${CMAKE_CURRENT_SOURCE_DIR}/include
    ${CMAKE_CURRENT_SOURCE_DIR}/include/QNN)""", """target_include_directories(ffnative PRIVATE ${CMAKE_CURRENT_SOURCE_DIR}/include)
if(NOT FFNN_EXYNOS_ONLY)
    target_include_directories(ffnative PRIVATE ${CMAKE_CURRENT_SOURCE_DIR}/include/QNN)
else()
    target_compile_definitions(ffnative PRIVATE FFNN_EXYNOS_ONLY)
endif()"""),
("""option(FF_NCNN "Link the ncnn backend for non-Qualcomm parts" OFF)
set(NCNN_DIR""", """set(NCNN_DIR""")
])

edit(cpp / "ffnn.cpp", [
('#include "ffqnn.h"', '#ifndef FFNN_EXYNOS_ONLY\n#include "ffqnn.h"\n#endif'),
("""// Implemented in ffnn_qnn.cpp.
bool qnnInit(const InitSpec&);
Handle qnnOpen(const std::string&);
const char* qnnLastError();
DeviceInfo qnnDeviceInfo();
const std::vector<std::string>& qnnChain();
bool qnnVariantPresent(const std::string&);
void qnnUseTier(const std::string&);
const std::string& qnnTier();

#ifdef FFNN_HAVE_NCNN""", """#ifndef FFNN_EXYNOS_ONLY
// Implemented in ffnn_qnn.cpp.
bool qnnInit(const InitSpec&);
Handle qnnOpen(const std::string&);
const char* qnnLastError();
DeviceInfo qnnDeviceInfo();
const std::vector<std::string>& qnnChain();
bool qnnVariantPresent(const std::string&);
void qnnUseTier(const std::string&);
const std::string& qnnTier();
#endif

#ifdef FFNN_HAVE_NCNN"""),
("""Backend g_active = Backend::Qnn;
bool g_ready""", """#ifdef FFNN_EXYNOS_ONLY
Backend g_active = Backend::Ncnn;
#else
Backend g_active = Backend::Qnn;
#endif
bool g_ready"""),
("""  if (b == Backend::Auto) {
    // FFBACKEND""", """  if (b == Backend::Auto) {
#ifdef FFNN_EXYNOS_ONLY
    return init(Backend::Ncnn, spec);
#else
    // FFBACKEND"""),
("""    if (init(Backend::Qnn, spec)) return true;
    return init(Backend::Ncnn, spec);
  }
  g_active = b;""", """    if (init(Backend::Qnn, spec)) return true;
    return init(Backend::Ncnn, spec);
#endif
  }
#ifdef FFNN_EXYNOS_ONLY
  if (b == Backend::Qnn) { g_active = Backend::Ncnn; g_ready = false; return false; }
#endif
  g_active = b;"""),
("""    case Backend::Qnn:
      g_ready = qnnInit(spec);
      return g_ready;""", """    case Backend::Qnn:
#ifndef FFNN_EXYNOS_ONLY
      g_ready = qnnInit(spec);
      return g_ready;
#else
      g_ready = false;
      return false;
#endif"""),
("""    case Backend::Qnn: inner = qnnOpen(logicalName); break;""", """    case Backend::Qnn:
#ifndef FFNN_EXYNOS_ONLY
      inner = qnnOpen(logicalName); break;
#else
      return nullptr;
#endif"""),
("""#ifdef FFNN_HAVE_NCNN
  if (r->backend == Backend::Ncnn) ncnnRelease(r->inner);
  else ffqnn::release(r->inner);
#else
  ffqnn::release(r->inner);
#endif""", """#ifdef FFNN_HAVE_NCNN
  if (r->backend == Backend::Ncnn) ncnnRelease(r->inner);
#ifndef FFNN_EXYNOS_ONLY
  else ffqnn::release(r->inner);
#endif
#else
#ifndef FFNN_EXYNOS_ONLY
  ffqnn::release(r->inner);
#endif
#endif"""),
("""#ifdef FFNN_HAVE_NCNN
  if (r->backend == Backend::Ncnn) return ncnnExecute(r->inner, names, data, outs);
#endif
  return ffqnn::execute(r->inner, names, data, outs);""", """#ifdef FFNN_HAVE_NCNN
  if (r->backend == Backend::Ncnn) return ncnnExecute(r->inner, names, data, outs);
#endif
#ifndef FFNN_EXYNOS_ONLY
  return ffqnn::execute(r->inner, names, data, outs);
#else
  return false;
#endif"""),
("""#ifdef FFNN_HAVE_NCNN
  if (r->backend == Backend::Ncnn) return ncnnOutputShapes(r->inner);
#endif
  return ffqnn::outputShapes(r->inner);""", """#ifdef FFNN_HAVE_NCNN
  if (r->backend == Backend::Ncnn) return ncnnOutputShapes(r->inner);
#endif
#ifndef FFNN_EXYNOS_ONLY
  return ffqnn::outputShapes(r->inner);
#else
  return {};
#endif"""),
("""#ifdef FFNN_HAVE_NCNN
  if (r->backend == Backend::Ncnn) return {};
#endif
  return ffqnn::outputNames(r->inner);""", """#ifdef FFNN_HAVE_NCNN
  if (r->backend == Backend::Ncnn) return {};
#endif
#ifndef FFNN_EXYNOS_ONLY
  return ffqnn::outputNames(r->inner);
#else
  return {};
#endif"""),
("""#ifdef FFNN_HAVE_NCNN
  if (r->backend == Backend::Ncnn) return ncnnInputNames(r->inner);
#endif
  return ffqnn::inputNames(r->inner);""", """#ifdef FFNN_HAVE_NCNN
  if (r->backend == Backend::Ncnn) return ncnnInputNames(r->inner);
#endif
#ifndef FFNN_EXYNOS_ONLY
  return ffqnn::inputNames(r->inner);
#else
  return {};
#endif"""),
("""#ifdef FFNN_HAVE_NCNN
  if (r->backend == Backend::Ncnn) return ncnnInputShapes(r->inner);
#endif
  return ffqnn::inputShapes(r->inner);""", """#ifdef FFNN_HAVE_NCNN
  if (r->backend == Backend::Ncnn) return ncnnInputShapes(r->inner);
#endif
#ifndef FFNN_EXYNOS_ONLY
  return ffqnn::inputShapes(r->inner);
#else
  return {};
#endif"""),
("""    case Backend::Qnn: return qnnLastError();""", """    case Backend::Qnn:
#ifndef FFNN_EXYNOS_ONLY
      return qnnLastError();
#else
      return "QNN is unavailable in the Exynos-only build";
#endif"""),
("""    case Backend::Qnn: return qnnDeviceInfo();""", """    case Backend::Qnn:
#ifndef FFNN_EXYNOS_ONLY
      return qnnDeviceInfo();
#else
      return DeviceInfo();
#endif"""),
("""    case Backend::Qnn: return qnnChain();""", """    case Backend::Qnn:
#ifndef FFNN_EXYNOS_ONLY
      return qnnChain();
#else
      return {};
#endif"""),
("""    case Backend::Qnn: return qnnVariantPresent(v);""", """    case Backend::Qnn:
#ifndef FFNN_EXYNOS_ONLY
      return qnnVariantPresent(v);
#else
      return false;
#endif"""),
("""void useVariant(const std::string& v) {
  if (g_active == Backend::Qnn) qnnUseTier(v);
}""", """void useVariant(const std::string& v) {
#ifndef FFNN_EXYNOS_ONLY
  if (g_active == Backend::Qnn) qnnUseTier(v);
#else
  (void)v;
#endif
}"""),
("""  static const std::string none;
  return g_active == Backend::Qnn ? qnnTier() : none;""", """  static const std::string none;
#ifndef FFNN_EXYNOS_ONLY
  return g_active == Backend::Qnn ? qnnTier() : none;
#else
  return none;
#endif""")
])

edit(cpp / "ffjni.cpp", [
('#include "ffqnn.h"', '#ifndef FFNN_EXYNOS_ONLY\n#include "ffqnn.h"\n#endif'),
("""Java_com_facefusion_mobile_NativePipe_probeTier(JNIEnv* env, jclass, jstring jLib,
                                                jstring jSkel) {""", """Java_com_facefusion_mobile_NativePipe_probeTier(JNIEnv* env, jclass, jstring jLib,
                                                jstring jSkel) {
#ifdef FFNN_EXYNOS_ONLY
  (void)jLib; (void)jSkel;
  return env->NewStringUTF("ncnn");
#else"""),
("""  return env->NewStringUTF(ffqnn::pickTier(ffqnn::deviceInfo()).c_str());
}""", """  return env->NewStringUTF(ffqnn::pickTier(ffqnn::deviceInfo()).c_str());
#endif
}"""),
("""Java_com_facefusion_mobile_NativePipe_probeTierChain(JNIEnv* env, jclass, jstring jLib,
                                                     jstring jSkel) {""", """Java_com_facefusion_mobile_NativePipe_probeTierChain(JNIEnv* env, jclass, jstring jLib,
                                                     jstring jSkel) {
#ifdef FFNN_EXYNOS_ONLY
  (void)jSkel;
  ffnn::InitSpec spec; spec.libDir = jstr(env, jLib); spec.modelDir = spec.libDir;
  if (!ffnn::init(ffnn::Backend::Ncnn, spec)) { g_err = ffnn::lastError(); return env->NewStringUTF(""); }
  return env->NewStringUTF("ncnn");
#else"""),
("""  return env->NewStringUTF(out.c_str());
}

// "yes" | "no" | "unknown".""", """  return env->NewStringUTF(out.c_str());
#endif
}

// "yes" | "no" | "unknown"."""),
("""Java_com_facefusion_mobile_NativePipe_probeFp16(JNIEnv* env, jclass, jstring jLib,
                                                jstring jSkel, jstring jCanaryDir) {""", """Java_com_facefusion_mobile_NativePipe_probeFp16(JNIEnv* env, jclass, jstring jLib,
                                                jstring jSkel, jstring jCanaryDir) {
#ifdef FFNN_EXYNOS_ONLY
  (void)jLib; (void)jSkel; (void)jCanaryDir;
  return env->NewStringUTF("unknown");
#else"""),
("""      return env->NewStringUTF("unknown");
  }
}

// What the HTP actually reports""", """      return env->NewStringUTF("unknown");
  }
#endif
}

// What the HTP actually reports"""),
("""Java_com_facefusion_mobile_NativePipe_probeDeviceInfo(JNIEnv* env, jclass, jstring jLib,
                                                       jstring jSkel) {""", """Java_com_facefusion_mobile_NativePipe_probeDeviceInfo(JNIEnv* env, jclass, jstring jLib,
                                                       jstring jSkel) {
#ifdef FFNN_EXYNOS_ONLY
  (void)jSkel;
  ffnn::InitSpec spec; spec.libDir = jstr(env, jLib); spec.modelDir = spec.libDir;
  if (!ffnn::init(ffnn::Backend::Ncnn, spec)) {
    g_err = ffnn::lastError(); return env->NewStringUTF("ok=0;backend=ncnn");
  }
  const auto d = ffnn::deviceInfo(ffnn::Backend::Ncnn);
  std::string out = std::string("ok=1;backend=ncnn;gpu=") + (d.gpu ? "1" : "0");
  if (!d.name.empty()) out += ";name=" + d.name;
  return env->NewStringUTF(out.c_str());
#else"""),
("""  return env->NewStringUTF(s.c_str());
}

// Was the ncnn backend LINKED""", """  return env->NewStringUTF(s.c_str());
#endif
}

// Was the ncnn backend LINKED""")
])

gradle = android / "app/build.gradle.kts"
edit(gradle, [
("""val ncnnDir = file("../ncnn")
val hasNcnn = File(ncnnDir, "lib/libncnn.a").exists()""", """val ncnnDir = file("../ncnn")
val hasNcnn = File(ncnnDir, "lib/libncnn.a").exists()
val exynosOnly = providers.gradleProperty("exynosOnly").orNull == "true"
if (exynosOnly && !hasNcnn) {
    throw GradleException("Exynos-only build requires staged ncnn libraries at ${ncnnDir.absolutePath}; see stage_ncnn.sh")
}"""),
("""tasks.named("preBuild") {
    dependsOn(qnnStage)
}""", """if (!exynosOnly) {
    tasks.named("preBuild") { dependsOn(qnnStage) }
} else {
    logger.lifecycle("Building Exynos-only ncnn variant; QNN staging is disabled")
}"""),
("""                arguments += listOf("-DANDROID_STL=c++_shared")
                if (hasNcnn) {""", """                arguments += listOf("-DANDROID_STL=c++_shared")
                if (exynosOnly) {
                    arguments += listOf("-DFFNN_EXYNOS_ONLY=ON", "-DFF_NCNN=ON")
                }
                if (hasNcnn) {""")
])

# Carry the verified local model-pack importer into the extracted Android source.
import shutil
repo_root = Path(__file__).resolve().parents[1]
importer = repo_root / "work/android/app/src/main/java/com/facefusion/mobile/LocalModelPackImporter.kt"
target = android / "app/src/main/java/com/facefusion/mobile/LocalModelPackImporter.kt"
if not importer.is_file():
    raise SystemExit(f"Missing local model-pack importer: {importer}")
target.parent.mkdir(parents=True, exist_ok=True)
shutil.copy2(importer, target)

# Add a document-picker entry point to import a locally stored, hash-verified ZIP pack.
settings = android / "app/src/main/java/com/facefusion/mobile/ui/SettingsScreen.kt"
edit(settings, [
("""import androidx.compose.runtime.saveable.rememberSaveable""", """import androidx.compose.runtime.saveable.rememberSaveable
import androidx.activity.compose.rememberLauncherForActivityResult
import androidx.activity.result.contract.ActivityResultContracts
import androidx.compose.ui.platform.LocalContext
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.launch
import kotlinx.coroutines.withContext
import com.facefusion.mobile.LocalModelPackImporter"""),
("""    var confirming by remember { mutableStateOf<ModelRow?>(null) }

    // SUB-TABS.""", """    var confirming by remember { mutableStateOf<ModelRow?>(null) }
    val context = LocalContext.current
    val importScope = rememberCoroutineScope()
    var importMessage by remember { mutableStateOf<String?>(null) }
    var importing by remember { mutableStateOf(false) }
    val modelPackPicker = rememberLauncherForActivityResult(
        ActivityResultContracts.OpenDocument()
    ) { uri ->
        if (uri != null) {
            importing = true
            importMessage = null
            importScope.launch {
                val outcome = runCatching {
                    withContext(Dispatchers.IO) {
                        LocalModelPackImporter.importPack(context, uri)
                    }
                }
                importing = false
                outcome.fold(
                    {
                        importMessage = "Imported ${it.imported.size} model files (${mb(it.totalBytes)})."
                        onModelPackImported()
                    },
                    { importMessage = "Import failed: ${it.message ?: "invalid model pack"}" }
                )
            }
        }
    }

    // SUB-TABS."""),
("""        if (tab == 0) {
        // ---------------------------------------------------------------- models""", """        if (tab == 0) {
        // ---------------------------------------------------------------- models
        Card(Modifier.fillMaxWidth()) {
            Column(Modifier.padding(14.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) {
                Text("Offline model pack", style = MaterialTheme.typography.titleSmall)
                Text("Choose a ZIP pack with manifest.json and SHA-256 hashes. Files are checked before installation.",
                    style = MaterialTheme.typography.bodySmall,
                    color = MaterialTheme.colorScheme.onSurfaceVariant)
                Button(onClick = { modelPackPicker.launch(arrayOf("application/zip", "application/octet-stream", "*/*")) },
                    enabled = !importing && !ModelDownload.running) {
                    Text(if (importing) "Importing…" else "Import model pack (.zip)")
                }
                importMessage?.let { Text(it, style = MaterialTheme.typography.bodySmall) }
            }
        }"""),
("""    onDownloadSource: (String) -> Unit = {},
    modifier: Modifier = Modifier,
) {""", """    onDownloadSource: (String) -> Unit = {},
    onModelPackImported: () -> Unit = {},
    modifier: Modifier = Modifier,
) {""")
])

main_activity = android / "app/src/main/java/com/facefusion/mobile/MainActivity.kt"
edit(main_activity, [
("""                                onDownloadModel = { m -> onDownloadTapped(m.files) },
                                onDeleteModel = { m ->""", """                                onDownloadModel = { m -> onDownloadTapped(m.files) },
                                onModelPackImported = {
                                    modelsVersion++
                                    refreshModelsMissing()
                                    previewOptionsChanged(hard = true)
                                },
                                onDeleteModel = { m ->""")
])

print("Applied Exynos-only ncnn source changes and offline model-pack UI.")

# This script is intentionally idempotence-guarded: it aborts rather than silently patching drifted sources.
# CI retry marker: Android SDK setup now uses the runner's preinstalled command-line tools directly.
