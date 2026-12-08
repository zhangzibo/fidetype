package org.fidetype.mobilecheck

import android.app.Activity
import android.app.Instrumentation
import android.os.Bundle

class VectorInstrumentation : Instrumentation() {
    override fun onCreate(arguments: Bundle?) {
        super.onCreate(arguments)
        start()
    }

    override fun onStart() {
        val result = Bundle()
        try {
            checkVectors { file ->
                context.assets.open(file).bufferedReader(Charsets.UTF_8).use { it.readLines() }
            }
            result.putString("vectors", "PASS")
            finish(Activity.RESULT_OK, result)
        } catch (failure: Throwable) {
            result.putString("error", failure.stackTraceToString())
            finish(Activity.RESULT_CANCELED, result)
        }
    }
}
