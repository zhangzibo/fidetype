package org.fidetype.ime

import android.os.Bundle
import android.text.Editable
import android.text.Selection
import android.view.inputmethod.BaseInputConnection
import android.view.inputmethod.InputConnection
import android.widget.EditText
import android.content.Context
import org.junit.Assert.*

internal fun checkOwnedEditor(context: Context) {
    val field = EditText(context)
    Selection.setSelection(field.text, 0)
    var grant: String? = null
    lateinit var service: CollectorIme
    var pendingLine: String? = null
    val editor = object : BaseInputConnection(field, true) {
        var checkWrites = false
        var expectedWrite: String? = null
        var writing = false

        override fun commitText(text: CharSequence, newCursorPosition: Int): Boolean {
            var pending = 0
            service.inspectAudit { line, output, result ->
                if (result == InsertionResult.UNCERTAIN) {
                    pending++
                    assertTrue("Wrong source decision", line == pendingLine)
                    assertTrue("Wrong editor payload", output == text.toString())
                }
            }
            assertEquals(1, pending)
            if (!checkWrites) return super.commitText(text, newCursorPosition)
            assertTrue("Unexpected or repeated editor call", expectedWrite != null)
            assertTrue("Incorrect generated insertion", text.toString() == expectedWrite)
            assertTrue("Incorrect cursor request", newCursorPosition == 1)
            expectedWrite = null
            writing = true
            val accepted = super.commitText(text, newCursorPosition)
            writing = false
            assertTrue("Editor rejected insertion", accepted)
            return accepted
        }

        override fun getEditable(): Editable = field.text
        override fun performPrivateCommand(action: String?, data: Bundle?): Boolean {
            if (action != CollectorCommands.READY) return false
            grant = data?.getString(CollectorCommands.GRANT)
            return grant != null
        }
    }
    var target: InputConnection? = editor
    service = object : CollectorIme() {
        override fun getCurrentInputConnection(): InputConnection? = target
    }
    fun send(index: Int, key: String?, counts: String = """"n_words_committed":1""") {
        val line = """{"type":"trust_decision","session":"test","seq":$index,"utterance":$index,
            "score_semantics":"calibrated_prob","p_top1":0.9,"is_final":true,"action":"COMMIT","shown":["word hidden"],$counts}"""
        pendingLine = line
        service.onAppPrivateCommand(CollectorCommands.DECISION, Bundle().apply {
            putString(CollectorCommands.GRANT, key)
            putString(CollectorCommands.LINE, line)
        })
    }
    send(0, null)
    assertEquals("", field.text.toString())
    service.toggleDelivery()
    val first = requireNotNull(grant)
    send(0, first)
    send(0, first)
    service.toggleDelivery()
    send(1, first)
    service.toggleDelivery()
    val second = requireNotNull(grant)
    assertNotEquals(first, second)
    send(1, first)
    send(0, second)
    assertEquals("word", field.text.toString())
    send(1, second)
    send(2, second, """"n_words_committed":1e309""")
    send(3, second, """"n_words_top1":1e309,"n_words_committed":1""")
    assertEquals("word word", field.text.toString())
    // The runner retains source lines only. Each check has a distinct call site.
    fun checkStage(expectedField: String) {
        assertTrue("Missing editor call", editor.expectedWrite == null)
        assertFalse("Editor call did not return", editor.writing)
        assertTrue("Editor readback mismatch", field.text.toString() == expectedField)
    }
    editor.checkWrites = true
    // Exponent, unsafe integer and decimal count tokens must never reach the editor.
    send(4, second, """"n_words_committed":1e300""")
    checkStage("word word")
    val largeInteger = "1" + "0".repeat(1100)
    send(5, second, """"n_words_committed":$largeInteger""")
    checkStage("word word")
    send(6, second, """"n_words_top1":$largeInteger,"n_words_committed":1.00000000000000001""")
    checkStage("word word")
    fun submit(line: String) {
        pendingLine = line
        service.onAppPrivateCommand(CollectorCommands.DECISION, Bundle().apply {
            putString(CollectorCommands.GRANT, second)
            putString(CollectorCommands.LINE, line)
        })
    }
    fun validCount(index: Int, committed: Int) {
        submit("""{"type":"trust_decision","session":"valid-counts","seq":$index,"utterance":$index,
            "score_semantics":"calibrated_prob","p_top1":0.9,"is_final":true,"action":"COMMIT",
            "shown":["word hidden"],"n_words_top1":2,"n_words_committed":$committed}""")
    }
    editor.expectedWrite = " word hidden"
    validCount(0, 2)
    checkStage("word word word hidden")
    editor.expectedWrite = " word hidden"
    validCount(1, 2)
    checkStage("word word word hidden word hidden")
    editor.expectedWrite = " word"
    validCount(2, 1)
    checkStage("word word word hidden word hidden word")

    val prefix = """{"type":"trust_decision","session":"prefix","seq":0,"utterance":0,"action":"COMMIT",
        "is_final":true,"shown":["one\t\ud83c\udf1f"],"complete":false,"n_words_top1":3,
        "n_words_committed":2,"p_top1":0.95,"score_semantics":"calibrated_prob"}"""
    val afterPrefix = "word word word hidden word hidden word one\t\uD83C\uDF1F"
    editor.expectedWrite = " one\t\uD83C\uDF1F"
    submit(prefix)
    checkStage(afterPrefix)
    submit(prefix)
    checkStage(afterPrefix)
    // A new sequence number still cannot reopen a final utterance.
    submit(prefix.replace("\"seq\":0", "\"seq\":1"))
    checkStage(afterPrefix)
    submit(prefix.replace("\"prefix\"", "\"invalid\"").replace("0.95", "2.0"))
    checkStage(afterPrefix)
    target = null
    send(7, second)
    checkStage(afterPrefix)
    assertEquals("word word word hidden word hidden word one\t\uD83C\uDF1F", field.text.toString())
    var accepted = 0
    val dispatched = StringBuilder()
    service.inspectAudit { _, output, result ->
        assertEquals(InsertionResult.ACCEPTED, result)
        accepted++
        dispatched.append(output)
    }
    assertEquals(6, accepted)
    assertTrue("Audit differs from editor", dispatched.toString() == afterPrefix)
    service.onFinishInput()
    service.inspectAudit { _, _, _ -> fail("Ended field retained an audit entry") }
    checkCommitAudit()
}
