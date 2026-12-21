package org.fidetype.ime

import com.google.gson.Strictness
import com.google.gson.stream.JsonReader
import com.google.gson.stream.JsonToken
import java.io.StringReader
import java.io.Closeable
import org.fidetype.DecisionTracker
import kotlin.math.floor

internal enum class InsertionResult { UNCERTAIN, ACCEPTED, FAILED }

/** One editor field, confined to the thread that owns the input connection. */
internal class CommitStream : Closeable {
    private data class Cursor(var sequence: Long = -1, var utterance: Long = -1, var final: Boolean = false)
    // No generated toString or copy method for sensitive records.
    private class Attempt(val line: String, val output: String) {
        var result = InsertionResult.UNCERTAIN
    }

    private val owner = Thread.currentThread()
    private val attempts = ArrayList<Attempt>(MAX_ATTEMPTS)
    private var remainingUnits = 512 * 1024
    private var dispatching = false
    private var closed = false
    private val sessions = mutableMapOf<String, Cursor>()
    private var inserted = false
    private var tracker: DecisionTracker? = null

    override fun close() {
        check(Thread.currentThread() === owner)
        closed = true
        attempts.clear()
        sessions.clear()
        tracker?.close()
        tracker = null
    }

    fun inspectAudit(visit: (String, String, InsertionResult) -> Unit) {
        check(Thread.currentThread() === owner)
        for (index in attempts.indices) {
            if (closed) return
            val entry = attempts[index]
            visit(entry.line, entry.output, entry.result)
        }
    }

    fun deliver(line: String, insert: (String) -> Boolean) {
        check(Thread.currentThread() === owner && !closed)
        require(line.length <= MAX_RECORD)
        val fields = readFields(line)
        if (fields["type"] != "trust_decision") return
        val source = (fields["session"] ?: "") as? String ?: return
        val seq = fields["seq"] as? Long ?: return
        val cursor = sessions.getOrPut(source) {
            require(sessions.size < 64) { "Too many sessions in one editor" }
            Cursor()
        }
        val decision = (tracker ?: DecisionTracker().also { tracker = it }).push(line)
        if (seq <= cursor.sequence) return
        cursor.sequence = seq
        if ((fields["profile"] ?: "text") != "text") return
        val unit = fields["utterance"] as? Long ?: return
        if (unit < cursor.utterance || (unit == cursor.utterance && cursor.final)) return
        cursor.utterance = unit
        cursor.final = fields["is_final"] == true
        if (!cursor.final || fields["action"] != "COMMIT") return
        val first = decision.forwardableText ?: return
        if (fields["n_words_top1"] === Invalid || fields["n_words_committed"] === Invalid) return
        val n = fields["n_words_committed"] as? Int
        if (n == 0) return
        // Legacy producers can show extra words. Keep exact spacing inside the permitted prefix.
        val words = WORD.findAll(first).iterator()
        if (!words.hasNext()) return
        var end = first.length
        if (n != null) {
            var used = 0
            while (used < n && words.hasNext()) {
                end = words.next().range.last + 1
                used++
            }
            if (!words.hasNext()) end = first.length
        }
        val committed = first.substring(0, end)
        // Consume the final identity before crossing into an editor. A failing
        // editor could already have inserted it.
        val output = (if (inserted) " " else "") + committed
        val units = line.length + output.length
        check(!dispatching && attempts.size < MAX_ATTEMPTS && units <= remainingUnits) {
            "Cannot reserve editor audit entry"
        }
        val attempt = Attempt(line, output)
        attempts.add(attempt)
        remainingUnits -= units
        dispatching = true
        try {
            val accepted = insert(output)
            attempt.result = if (accepted) InsertionResult.ACCEPTED else InsertionResult.FAILED
            if (accepted) inserted = true
        } finally {
            // A throwing editor may already have inserted the text. Leave it uncertain.
            dispatching = false
        }
    }

    private object Invalid
    private companion object {
        const val MAX_ATTEMPTS = 128
        const val MAX_RECORD = 64 * 1024
        val WORD = Regex("[^\\p{javaWhitespace}\\p{Z}\\u0085]+")
        val fieldsOfInterest = setOf("type", "session", "profile", "action", "is_final", "shown",
                                    "seq", "utterance", "n_words_top1", "n_words_committed")
        val jsonNumber = Regex("-?(?:0|[1-9][0-9]*)(?:\\.[0-9]+)?(?:[eE][+-]?[0-9]+)?")

        // Gson's lookahead can reject valid long numbers even inside the record limit.
        // Shorten only complete numeric tokens. Preserve strings and invalid syntax.
        fun boundedNumbers(line: String): String = buildString(line.length) {
            var i = 0
            while (i < line.length) {
                val start = i
                when (line[i]) {
                    '"' -> {
                        i++
                        while (i < line.length) {
                            val ch = line[i++]
                            if (ch == '"') break
                            if (ch == '\\' && i < line.length) i++
                        }
                    }
                    '-', in '0'..'9' -> {
                        i++
                        while (i < line.length && line[i] in "0123456789.eE+-") i++
                        if (i - start > 20) {
                            val token = line.substring(start, i)
                            if (jsonNumber.matches(token)) {
                                if (token.any { it == '.' || it == 'E' || it == 'e' }) {
                                    val value = token.toDouble()
                                    append(when (value) {
                                        Double.POSITIVE_INFINITY -> "1e309"
                                        Double.NEGATIVE_INFINITY -> "-1e309"
                                        else -> value.toString()
                                    })
                                } else {
                                    // Outside Long range: invalid identity, or count beyond all shown words.
                                    append(if (token.startsWith('-')) "-99999999999999999999" else "99999999999999999999")
                                }
                                continue
                            }
                        }
                    }
                    else -> i++
                }
                append(line, start, i)
            }
        }

        fun wordCount(token: String): Any {
            // The shared JSON reader uses binary64 for decimal and exponent forms.
            // Integer tokens retain their value even beyond the finite binary64 range.
            if (token.any { it == '.' || it == 'e' || it == 'E' }) {
                val value = token.toDouble()
                return if (value.isFinite() && value >= 0 && value == floor(value)) value.toInt() else Invalid
            }
            if (token == "-0") return 0
            if (token.startsWith('-')) return Invalid
            // Counts above Int.MAX_VALUE always cover the entire bounded record.
            return token.toIntOrNull() ?: Int.MAX_VALUE
        }

        fun readFields(line: String): Map<String, Any?> = JsonReader(StringReader(boundedNumbers(line))).use { reader ->
            reader.strictness = Strictness.STRICT
            val fields = mutableMapOf<String, Any?>()
            reader.beginObject()
            while (reader.hasNext()) {
                val key = reader.nextName()
                if (key !in fieldsOfInterest) {
                    reader.skipValue()
                    continue
                }
                require(key !in fields) { "Ambiguous decision field" }
                val token = reader.peek()
                fields[key] = when {
                    key == "shown" && token == JsonToken.BEGIN_ARRAY -> {
                        reader.beginArray()
                        val first = if (reader.peek() == JsonToken.STRING) reader.nextString() else null
                        while (reader.hasNext()) reader.skipValue()
                        reader.endArray()
                        first
                    }
                    key == "is_final" && token == JsonToken.BOOLEAN -> reader.nextBoolean()
                    key in listOf("seq", "utterance") && token == JsonToken.NUMBER ->
                        reader.nextString().toLongOrNull()?.takeIf { it >= 0 } ?: Invalid
                    key in listOf("n_words_top1", "n_words_committed") && token == JsonToken.NUMBER ->
                        wordCount(reader.nextString())
                    key in listOf("n_words_top1", "n_words_committed") && token == JsonToken.NULL -> reader.nextNull().let { null }
                    key in listOf("type", "session", "profile", "action") && token == JsonToken.STRING -> reader.nextString()
                    else -> { reader.skipValue(); Invalid }
                }
            }
            reader.endObject()
            require(reader.peek() == JsonToken.END_DOCUMENT)
            fields
        }
    }
}
