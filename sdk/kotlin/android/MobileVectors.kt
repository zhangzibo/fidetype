package org.fidetype.mobilecheck

import org.fidetype.EventKind
import org.fidetype.NativeError
import org.fidetype.StreamValidator
import org.fidetype.ValidationException
import kotlin.math.abs
import kotlin.math.exp

internal fun checkVectors(read: (String) -> List<String>) {
    val cases = read("streaming.tsv").filter { it.isNotEmpty() }
    var validator: StreamValidator? = null
    var count = 0
    try {
        for (line in cases) {
            val (expected, record) = line.split('\t', limit = 2)
            if (expected == "case") {
                validator?.close()
                validator = StreamValidator()
                count++
                continue
            }
            val current = checkNotNull(validator)
            val actual = try {
                if (current.push(record).kind == EventKind.IGNORED) "ignore" else "accept"
            } catch (e: ValidationException) {
                check(e.error == NativeError.INVALID)
                if (e.message.orEmpty().contains("TD-4")) "refuse" else "refuse-header"
            }
            check(actual == expected) { "Case $count expected $expected, got $actual" }
        }
        check(count >= 6)
    } finally {
        validator?.close()
    }

    val files = read("files.tsv")
    check(files.size >= 31)
    for (line in files) {
        val (expected, file) = line.split('\t')
        val actual = StreamValidator().use { stream ->
            try {
                for (record in read(file)) if (record.isNotBlank()) stream.push(record)
                "accept"
            } catch (e: ValidationException) {
                check(e.error == NativeError.INVALID)
                "reject"
            }
        }
        check(actual == expected) { "$file expected $expected, got $actual" }
    }

    val retained = StreamValidator().use { stream ->
        val (header, frame) = read("v42-sparse-valid.jsonl")
        val width = stream.push(header).vocabularySize
        val event = stream.push(frame)
        val row = checkNotNull(event.row)
        check(event.kind == EventKind.FRAME && width == 28L && row.size == width.toInt())
        check(stream.push("""{"type":"end"}""").kind == EventKind.END)
        row
    }
    check(abs(exp(retained[0]) - 0.6) < 1e-6)
    check(abs(exp(retained[2]) - 0.1 / 26) < 1e-6)
    StreamValidator().use { stream ->
        val (header, frame) = read("v43-sparse-unnormalised.jsonl")
        stream.push(header)
        try {
            stream.push(frame)
            error("Accepted the invalid sparse frame")
        } catch (e: ValidationException) {
            check(e.error == NativeError.INVALID)
        }
    }
}
