package org.fidetype.ime

import org.junit.Assert.*
import org.junit.Test

class CommitStreamTest {
    private fun record(seq: Int, unit: Int, extra: String, source: String = "generated") =
        """{"type":"trust_decision","seq":$seq,"utterance":$unit,"session":"$source","score_semantics":"calibrated_prob","p_top1":0.9,$extra}"""

    @Test fun orderedFinalTextOnly() {
        val stream = CommitStream()
        val writes = mutableListOf<String>()
        fun send(seq: Int, unit: Int, extra: String, session: String = "generated") =
            stream.deliver(record(seq, unit, extra, session)) { writes.add(it) }
        val commit = """"action":"COMMIT","is_final":true,"shown":["yes  please"]"""
        send(0, 0, """"is_final":false,"action":"COMMIT","shown":["preview"]""")
        send(1, 0, """$commit,"n_words_committed":1.0,"complete":false""")
        // The tracker rejects decimal count tokens, even when numerically integral.
        assertTrue(writes.isEmpty())
        send(2, 0, commit)
        assertTrue(writes.isEmpty())
        // Exercise the valid prefix in a separate session with integer counts.
        send(0, 0, """$commit,"n_words_committed":1,"n_words_top1":2,"complete":false""", "valid")
        assertEquals(listOf("yes"), writes)
        send(3, 1, """"is_final":true,"action":"OFFER","shown":["offer"]""")
        send(4, 1, commit)
        send(5, 2, """$commit,"n_words_top1":true""")
        send(6, 2, commit)
        send(7, 3, """$commit,"profile":"intent"""")
        // The native tracker also observes rejected finals. A larger sequence
        // number cannot make the same final identity eligible for insertion.
        send(6, 4, commit)
        send(8, 4, commit)
        assertEquals(listOf("yes"), writes)
        send(9, 5, commit)
        send(0, 0, commit, "second")
        assertEquals(listOf("yes", " yes  please", " yes  please"), writes)
    }

    @Test fun ambiguousInsertionConsumesIdentity() {
        val stream = CommitStream()
        val line = record(1, 1, """"is_final":true,"action":"COMMIT","shown":["generated"]""")
        var calls = 0
        repeat(2) { stream.deliver(line) { calls++; false } }
        assertEquals(1, calls)
    }

    @Test fun malformedOrAmbiguousInput() {
        val stream = CommitStream()
        val line = record(0, 0, """"action":"OFFER","action":"COMMIT","is_final":true,"shown":["candidate"]""")
        for (invalid in listOf(line, "{'type':'trust_decision'}", "{}{}", "x".repeat(65537))) {
            assertThrows(Exception::class.java) { stream.deliver(invalid) { fail("Unexpected insertion"); true } }
        }
    }
}
