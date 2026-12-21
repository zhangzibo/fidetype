package org.fidetype.ime

// Also runnable on a host JVM with the desktop tracker.
fun main() = checkCommitAudit()

/** Generated records only. No editor, Android runtime or display is needed. */
internal fun checkCommitAudit() {
    fun record(index: Int, action: String = "COMMIT", reason: String = "generated") =
        """{"type":"trust_decision", "session":"audit","seq":$index,"utterance":$index,
            "is_final":true,"score_semantics":"calibrated_prob","p_top1":0.95,
            "action":"$action","shown":["one\ttwo extra"],"reason":"$reason",
            "complete":false,"n_words_top1":3,"n_words_committed":2}"""

    val stream = CommitStream()
    val accepted = record(3)
    val failed = record(4)
    val uncertain = record(5)
    val next = record(6)
    fun noWrite(line: String) = stream.deliver(line) { error("Unexpected dispatch") }
    stream.use {
        noWrite(record(0).replace("\"is_final\":true", "\"is_final\":false"))
        noWrite(record(1, "OFFER"))
        noWrite(record(2, "ABSTAIN"))
        stream.inspectAudit { _, _, _ -> error("Non-commit retained") }
        stream.deliver(accepted) { output ->
            var seen = false
            stream.inspectAudit { line, text, result ->
                check(!seen && line == accepted && text == output && text == "one\ttwo")
                check(result == InsertionResult.UNCERTAIN)
                seen = true
            }
            check(seen)
            true
        }
        noWrite(accepted)
        stream.deliver(failed) { false }
        noWrite(failed)
        val failure = IllegalStateException("Generated editor exception")
        val thrown = runCatching { stream.deliver(uncertain) { throw failure } }.exceptionOrNull()
        check(thrown === failure)
        noWrite(uncertain)
        stream.deliver(next) { true }
        val sources = listOf(accepted, failed, uncertain, next)
        val outcomes = listOf(InsertionResult.ACCEPTED, InsertionResult.FAILED,
            InsertionResult.UNCERTAIN, InsertionResult.ACCEPTED)
        var count = 0
        stream.inspectAudit { line, output, result ->
            check(line == sources[count] && result == outcomes[count])
            check(output == if (count == 0) "one\ttwo" else " one\ttwo")
            count++
        }
        check(count == sources.size)
    }
    stream.inspectAudit { _, _, _ -> error("Closed stream retained an attempt") }
    var callbacks = 0
    check(runCatching { stream.deliver(record(7)) { callbacks++; true } }.isFailure)
    check(callbacks == 0)

    // A rejected insertion does not earn a separator. Ending the field during
    // dispatch must not restore an entry when the editor returns.
    CommitStream().use { fresh ->
        fresh.deliver(record(0)) { false }
        fresh.deliver(record(1)) { text ->
            check(text == "one\ttwo")
            fresh.close()
            true
        }
        fresh.inspectAudit { _, _, _ -> error("Entry survived field teardown") }
    }

    fun checkLimit(size: Int, reason: String) {
        CommitStream().use { limited ->
            var writes = 0
            fun attempt(i: Int) = limited.deliver(record(i, reason = reason)) { writes++; true }
            repeat(size) { attempt(it) }
            check(writes == size)
            check(runCatching { attempt(size) }.exceptionOrNull() is IllegalStateException)
            check(writes == size)
            var retained = 0
            limited.inspectAudit { line, _, result ->
                check(line == record(retained, reason = reason) && result == InsertionResult.ACCEPTED)
                retained++
            }
            check(retained == size)
        }
    }
    checkLimit(128, "generated")
    checkLimit(8, "x".repeat(60 * 1024))
}
