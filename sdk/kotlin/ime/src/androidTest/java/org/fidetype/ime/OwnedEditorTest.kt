package org.fidetype.ime

import androidx.test.platform.app.InstrumentationRegistry
import org.junit.Test
import java.util.concurrent.FutureTask

class OwnedEditorTest {
    @Test fun privateCommandEditsOnlyTheArmedField() {
        val instrumentation = InstrumentationRegistry.getInstrumentation()
        val work = FutureTask { checkOwnedEditor(instrumentation.targetContext) }
        instrumentation.runOnMainSync(work)
        work.get()
    }
}
