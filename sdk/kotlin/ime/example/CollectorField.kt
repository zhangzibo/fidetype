package org.fidetype.ime.example

import android.content.Context
import android.os.Bundle
import android.view.inputmethod.EditorInfo
import android.view.inputmethod.InputConnection
import android.view.inputmethod.InputConnectionWrapper
import android.view.inputmethod.InputMethodManager
import android.widget.EditText

/** Cooperating editor. Call sendDecision on its UI thread for each ordered JSONL record. */
class CollectorField(context: Context) : EditText(context) {
    private var grant: String? = null

    override fun onCreateInputConnection(outAttrs: EditorInfo): InputConnection? {
        grant = null
        val base = super.onCreateInputConnection(outAttrs) ?: return null
        return object : InputConnectionWrapper(base, false) {
            override fun performPrivateCommand(action: String?, data: Bundle?): Boolean {
                if (action != "org.fidetype.ime.READY") return super.performPrivateCommand(action, data)
                grant = data?.getString("grant")
                return grant != null
            }
        }
    }

    fun sendDecision(line: String) {
        val id = grant ?: return
        val manager = context.getSystemService(InputMethodManager::class.java)
        if (!hasFocus() || !manager.isActive(this)) return
        manager.sendAppPrivateCommand(this, "org.fidetype.ime.DECISION", Bundle().apply {
            putString("grant", id)
            putString("line", line)
        })
    }
}
