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
    val editor = object : BaseInputConnection(field, true) {
        override fun getEditable(): Editable = field.text
        override fun performPrivateCommand(action: String?, data: Bundle?): Boolean {
            if (action != CollectorCommands.READY) return false
            grant = data?.getString(CollectorCommands.GRANT)
            return grant != null
        }
    }
    var target: InputConnection? = editor
    val service = object : CollectorIme() {
        override fun getCurrentInputConnection(): InputConnection? = target
    }
    fun send(index: Int, key: String?, counts: String = """"n_words_committed":1""") {
        val line = """{"type":"trust_decision","session":"test","seq":$index,"utterance":$index,
            "score_semantics":"calibrated_prob","p_top1":0.9,"is_final":true,"action":"COMMIT","shown":["word hidden"],$counts}"""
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
    send(4, second, """"n_words_committed":1e300""")
    val largeInteger = "1" + "0".repeat(1100)
    send(5, second, """"n_words_committed":$largeInteger""")
    send(6, second, """"n_words_top1":$largeInteger,"n_words_committed":1.00000000000000001""")
    fun submit(line: String) {
        service.onAppPrivateCommand(CollectorCommands.DECISION, Bundle().apply {
            putString(CollectorCommands.GRANT, second)
            putString(CollectorCommands.LINE, line)
        })
    }
    val prefix = """{"type":"trust_decision","session":"prefix","seq":0,"utterance":0,"action":"COMMIT",
        "is_final":true,"shown":["one\t\ud83c\udf1f"],"complete":false,"n_words_top1":3,
        "n_words_committed":2,"p_top1":0.95,"score_semantics":"calibrated_prob"}"""
    submit(prefix)
    submit(prefix)
    // A new sequence number still cannot reopen a final utterance.
    submit(prefix.replace("\"seq\":0", "\"seq\":1"))
    submit(prefix.replace("\"prefix\"", "\"invalid\"").replace("0.95", "2.0"))
    target = null
    send(7, second)
    assertEquals("word word word hidden word hidden word one\t\uD83C\uDF1F", field.text.toString())
}
