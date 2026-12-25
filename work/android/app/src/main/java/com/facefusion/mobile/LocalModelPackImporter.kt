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

    data class Result(val imported: List<String>, val totalBytes: Long)

    fun import(context: Context, uri: Uri): Result {
        val root = ModelPaths.dir(context)
        val staging = File(root, ".import-${System.nanoTime()}").apply {
            check(mkdirs()) { "Cannot create model staging directory" }
        }
        try {
            val entries = linkedMapOf<String, Pair<Long, String>>()
            var manifestSeen = false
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
                            val bytes = zip.readBytes()
                            require(bytes.size <= MAX_MANIFEST_BYTES) { "Manifest too large" }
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
                                require(size in 1..MAX_FILE_BYTES) { "Invalid model size: $fileName" }
                                require(hash.matches(Regex("[0-9a-f]{64}"))) { "Invalid SHA-256: $fileName" }
                                require(entries.put(fileName, size to hash) == null) {
                                    "Duplicate manifest file: $fileName"
                                }
                            }
                            require(entries.isNotEmpty()) { "Empty model pack" }
                        } else {
                            require(manifestSeen) { "manifest.json must be the first ZIP entry" }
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
            // Keep any existing model until its replacement has passed all checks.
            for (name in entries.keys) {
                val staged = File(staging, name)
                val destination = File(root, name)
                val backup = File(root, ".$name.import-backup")
                if (destination.exists()) {
                    check(destination.renameTo(backup)) { "Cannot stage existing model: $name" }
                }
                if (!staged.renameTo(destination)) {
                    if (backup.exists()) backup.renameTo(destination)
                    error("Cannot install model: $name")
                }
                backup.delete()
            }
            return Result(entries.keys.toList(), importedBytes)
        } finally {
            staging.deleteRecursively()
        }
    }
}
