package com.facefusion.mobile

import android.content.Context
import android.net.Uri
import org.json.JSONObject
import java.io.File
import java.security.MessageDigest
import java.util.zip.ZipInputStream

/**
 * Imports an offline model pack.
 *
 * Pack format: ZIP containing manifest.json and flat model files. The manifest is
 * { "format": "facefusion-model-pack", "version": 1,
 *   "files": [{ "name": "...", "bytes": 123, "sha256": "64 hex chars" }] }.
 * Files are staged first, verified against the pack manifest, then atomically renamed.
 * ZIP paths, duplicate names, oversized entries, and unlisted payloads are rejected.
 */
object LocalModelPackImporter {
    private const val MANIFEST = "manifest.json"
    private const val FORMAT = "facefusion-model-pack"
    private const val MAX_MANIFEST_BYTES = 1024 * 1024
    private const val MAX_FILE_BYTES = 2L * 1024 * 1024 * 1024
    private const val MAX_PACK_BYTES = 2L * 1024 * 1024 * 1024
    // The Exynos build loads only these ncnn graphs. Never let a self-described ZIP
    // replace arbitrary files in the app's model directory.
    private val NCNN_STEMS = setOf(
        "yoloface_8n_b1", "2dfan4_heatmaps", "arcface_w600k_r50_b1",
        "hyperswap_1a_256_fp32", "hyperswap_1b_256_fp32",
        "hyperswap_1c_256_fp32", "gpen_ncnn", "nsfw_2_sim"
    )

    // The safety gate is not trusted merely because a ZIP's own manifest says its
    // bytes are correct. Pin the approved ncnn checker digests in the app, matching
    // ModelDownload.PINNED, so an imported pack cannot silently replace the gate.
    private val PINNED_NCNN_HASHES = mapOf(
        "nsfw_2_sim.ncnn.param" to "6200fb9e859cfa59a596650dcdcabf4027475c931f4f9f22037ea5c761f0c629",
        "nsfw_2_sim.ncnn.bin" to "6fbff5ebe0919c3ed5518c2abebd08027bb4d3ffb2f37e805e5e4a3849ec67d1"
    )

    data class Result(val imported: List<String>, val totalBytes: Long)

    private fun ZipInputStream.readBounded(limit: Int): ByteArray {
        val output = java.io.ByteArrayOutputStream()
        val buffer = ByteArray(8192)
        var total = 0
        while (true) {
            val count = read(buffer)
            if (count < 0) break
            total += count
            require(total <= limit) { "Manifest too large" }
            output.write(buffer, 0, count)
        }
        return output.toByteArray()
    }

    fun importPack(context: Context, uri: Uri): Result {
        val root = ModelPaths.dir(context)
        val staging = File(root, ".import-${System.nanoTime()}").apply {
            check(mkdirs()) { "Cannot create model staging directory" }
        }
        try {
            val entries = linkedMapOf<String, Pair<Long, String>>()
            var manifestSeen = false
            val seenPayloads = mutableSetOf<String>()
            var importedBytes = 0L
            context.contentResolver.openInputStream(uri)?.use { raw ->
                ZipInputStream(raw).use { zip ->
                    while (true) {
                        val item = zip.nextEntry ?: break
                        val name = item.name
                        require(!item.isDirectory && !name.startsWith("/") &&
                            !name.contains('/') && !name.contains('\\') &&
                            name != "." && name != "..") { "Unsafe ZIP entry: $name" }
                        if (name == MANIFEST) {
                            require(!manifestSeen) { "Duplicate manifest" }
                            manifestSeen = true
                            val bytes = zip.readBounded(MAX_MANIFEST_BYTES)
                            require(bytes.isNotEmpty()) { "Empty manifest" }
                            val json = JSONObject(bytes.toString(Charsets.UTF_8))
                            require(json.optString("format") == FORMAT &&
                                json.optInt("version") == 1) { "Unsupported model pack" }
                            val files = json.getJSONArray("files")
                            for (i in 0 until files.length()) {
                                val f = files.getJSONObject(i)
                                val fileName = f.getString("name")
                                val size = f.getLong("bytes")
                                val hash = f.getString("sha256").lowercase()
                                require(fileName.isNotBlank() && fileName == File(fileName).name &&
                                    !fileName.startsWith(".") && !fileName.contains('/') &&
                                    !fileName.contains('\\')) { "Unsafe model filename" }
                                val suffix = when {
                                    fileName.endsWith(".ncnn.param") -> ".ncnn.param"
                                    fileName.endsWith(".ncnn.bin") -> ".ncnn.bin"
                                    else -> error("Unsupported model file: $fileName")
                                }
                                val stem = fileName.removeSuffix(suffix)
                                require(stem in NCNN_STEMS) { "Unknown ncnn model: $fileName" }
                                require(size in 1..MAX_FILE_BYTES) { "Invalid model size: $fileName" }
                                require(hash.matches(Regex("[0-9a-f]{64}"))) { "Invalid SHA-256: $fileName" }
                                PINNED_NCNN_HASHES[fileName]?.let { pinned ->
                                    require(hash == pinned) { "Pinned safety model hash mismatch: $fileName" }
                                }
                                require(entries.put(fileName, size to hash) == null) {
                                    "Duplicate manifest file: $fileName"
                                }
                            }
                            require(entries.isNotEmpty()) { "Empty model pack" }
                            require(entries.values.sumOf { it.first } <= MAX_PACK_BYTES) {
                                "Model pack exceeds 2 GiB"
                            }
                            // Each ncnn graph is an inseparable .param/.bin pair. Importing
                            // only half could combine weights from different revisions.
                            val stems = entries.keys.mapNotNull { name ->
                                when {
                                    name.endsWith(".ncnn.param") -> name.removeSuffix(".ncnn.param")
                                    name.endsWith(".ncnn.bin") -> name.removeSuffix(".ncnn.bin")
                                    else -> null
                                }
                            }.toSet()
                            for (stem in stems) {
                                require("$stem.ncnn.param" in entries && "$stem.ncnn.bin" in entries) {
                                    "Incomplete ncnn model pair: $stem"
                                }
                            }
                        } else {
                            require(manifestSeen) { "manifest.json must be the first ZIP entry" }
                            require(seenPayloads.add(name)) { "Duplicate ZIP payload: $name" }
                            val expected = entries[name] ?: error("Unlisted file in pack: $name")
                            val target = File(staging, name)
                            val digest = MessageDigest.getInstance("SHA-256")
                            var count = 0L
                            target.outputStream().buffered().use { out ->
                                val buffer = ByteArray(64 * 1024)
                                while (true) {
                                    val n = zip.read(buffer)
                                    if (n < 0) break
                                    count += n
                                    require(count <= expected.first) { "File exceeds declared size: $name" }
                                    digest.update(buffer, 0, n)
                                    out.write(buffer, 0, n)
                                }
                            }
                            require(count == expected.first) { "Wrong size for $name" }
                            val actual = digest.digest().joinToString("") { "%02x".format(it) }
                            require(actual == expected.second) { "SHA-256 mismatch: $name" }
                            importedBytes += count
                        }
                        zip.closeEntry()
                    }
                }
            } ?: error("Cannot open selected model pack")
            require(manifestSeen && entries.keys.all { File(staging, it).isFile }) {
                "Model pack is incomplete"
            }
            // Two-phase replacement: preserve every old file until all new files are installed.
            val backups = linkedMapOf<File, File>()
            val installed = mutableListOf<File>()
            try {
                for (name in entries.keys) {
                    val destination = File(root, name)
                    if (destination.exists()) {
                        val backup = File(staging, "backup-$name")
                        check(destination.renameTo(backup)) { "Cannot stage existing model: $name" }
                        backups[destination] = backup
                    }
                }
                for (name in entries.keys) {
                    val destination = File(root, name)
                    check(File(staging, name).renameTo(destination)) {
                        "Cannot install model: $name"
                    }
                    installed.add(destination)
                }
            } catch (failure: Throwable) {
                installed.forEach { it.delete() }
                backups.forEach { (destination, backup) ->
                    if (backup.exists()) backup.renameTo(destination)
                }
                throw failure
            }
            return Result(entries.keys.toList(), importedBytes)
        } finally {
            staging.deleteRecursively()
        }
    }
}
