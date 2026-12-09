package org.fidetype.ime

import android.inputmethodservice.InputMethodService
import android.os.Bundle
import android.view.View
import android.view.inputmethod.EditorInfo
import android.view.inputmethod.InputConnection
import android.widget.Button
import java.util.UUID

/** Editor-private messages. A grant is scoped to one input connection. */
object CollectorCommands {
    const val READY = "org.fidetype.ime.READY"
    const val DECISION = "org.fidetype.ime.DECISION"
    const val GRANT = "grant"
    const val LINE = "line"
}

internal class EditorDelivery {
    private var connection: InputConnection? = null
    private var grant: String? = null
    private var stream = CommitStream()
    private var malformed = false
    val armed get() = connection != null
    val stoppedAfterError get() = malformed

    fun disarm() {
        connection = null
        grant = null
    }

    fun finishEditor() {
        disarm()
        stream.close()
        stream = CommitStream()
        malformed = false
    }

    fun arm(editor: InputConnection) {
        disarm()
        if (malformed) return
        val id = UUID.randomUUID().toString()
        connection = editor
        grant = id
        val ready = Bundle().apply { putString(CollectorCommands.GRANT, id) }
        try {
            if (!editor.performPrivateCommand(CollectorCommands.READY, ready)) disarm()
        } catch (_: RuntimeException) {
            disarm()
        }
    }

    fun accept(editor: InputConnection?, action: String?, data: Bundle?) {
        if (action != CollectorCommands.DECISION || editor == null || editor !== connection ||
            data?.getString(CollectorCommands.GRANT) != grant) return
        val line = data?.getString(CollectorCommands.LINE) ?: return
        try {
            stream.deliver(line) { text -> editor.commitText(text, 1) }
        } catch (_: Exception) {
            // The unreadable record could have been a final. Stop this stream.
            malformed = true
            disarm()
        }
    }
}

open class CollectorIme : InputMethodService() {
    private val delivery = EditorDelivery()
    private var button: Button? = null

    override fun onCreateInputView(): View = Button(this).also {
        button = it
        it.setOnClickListener {
            toggleDelivery()
        }
        updateLabel()
    }

    internal fun toggleDelivery() {
        if (delivery.armed) delivery.disarm() else currentInputConnection?.let(delivery::arm)
        updateLabel()
    }

    private fun updateLabel() {
        button?.isEnabled = !delivery.stoppedAfterError
        button?.text = when {
            delivery.stoppedAfterError -> "Input stopped. Open a new field to start again."
            delivery.armed -> "Stop committed text"
            else -> "Allow committed text in this field"
        }
    }

    override fun onStartInput(attribute: EditorInfo?, restarting: Boolean) {
        if (restarting) delivery.disarm() else delivery.finishEditor()
        super.onStartInput(attribute, restarting)
        updateLabel()
    }

    override fun onFinishInputView(finishingInput: Boolean) {
        delivery.disarm()
        super.onFinishInputView(finishingInput)
        updateLabel()
    }

    override fun onFinishInput() {
        delivery.finishEditor()
        super.onFinishInput()
        updateLabel()
    }

    override fun onDestroy() {
        delivery.finishEditor()
        super.onDestroy()
    }

    override fun onAppPrivateCommand(action: String?, data: Bundle?) {
        delivery.accept(currentInputConnection, action, data)
        updateLabel()
    }
}
