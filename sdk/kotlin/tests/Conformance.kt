package org.fidetype.tests

import java.nio.charset.CharacterCodingException
import kotlin.math.abs
import kotlin.math.exp
import org.fidetype.*

private val header = """{"type":"header","spec_version":"0.1","source":"generated","vocab":["_","a","🌱"],"vocab_type":"char","blank_id":0,"frame_period":0.04,"meta":{"device.modality":"eeg","decoder.name":"generated","decoder.version":"1","decoder.causal":true,"decoder.calibration_method":"none","calibration.applied":false,"data.derived":true,"language":"en","lm.name":"none"}}"""
private val dense = """{"type":"frame","t":0,"log_probs":[-1.38629436112,-1.38629436112,-0.69314718056]}"""
private val sparse = """{"type":"frame","t":0.04,"top_ids":[0],"top_log_probs":[-0.51082562377],"rest_log_prob":-0.91629073187}"""
private val end = """{"type":"end"}"""

private inline fun <reified T : Throwable> fails(block: () -> Unit): T {
    try {
        block()
    } catch (e: Throwable) {
        if (e is T) return e
        throw e
    }
    error("Expected ${T::class.java.simpleName}")
}

fun main() {
    val validator = StreamValidator()
    val first = validator.use { v ->
        val h = v.push(header)
        check(h.kind == EventKind.HEADER && h.vocabularySize == 3L && h.row == null)
        val a = checkNotNull(v.push(dense).row)
        val b = v.push(sparse.encodeToByteArray())
        val row = checkNotNull(b.row)
        check(b.kind == EventKind.FRAME && b.timeSeconds == .04 && row.size == 3)
        check(abs(exp(row[0]) - .6) < 1e-9 && abs(exp(row[1]) - .2) < 1e-9)
        row[0] = 123.0
        check(v.push("""{"type":"segment_end","t":0.04}""").kind == EventKind.SEGMENT_END)
        check(v.push(end).kind == EventKind.END)
        check(v.push(dense).kind == EventKind.IGNORED)
        a
    }
    validator.close()
    fails<IllegalStateException> { validator.push(header) }
    check(first.size == 3 && abs(exp(first[0]) - .25) < 1e-9)
    StreamValidator().use { v ->
        val invalid = fails<ValidationException> { v.push(dense) }
        check(invalid.status == 3 && invalid.error == NativeError.INVALID && invalid.message!!.isNotBlank())
        val original = invalid.message
        val utf8 = fails<ValidationException> { v.push(byteArrayOf(0xff.toByte())) }
        check(utf8.status == 2 && utf8.error == NativeError.INVALID_UTF8)
        fails<IllegalArgumentException> { v.push("$header\u0000$end") }
        fails<CharacterCodingException> { v.push("\uD800") }
        check(invalid.message == original)
    }
    println("Generated stream, native errors and handle lifetime passed.")
}
