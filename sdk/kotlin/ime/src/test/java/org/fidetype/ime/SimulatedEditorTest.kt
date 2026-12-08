package org.fidetype.ime

import org.junit.Test
import org.junit.runner.RunWith
import org.robolectric.RobolectricTestRunner
import org.robolectric.RuntimeEnvironment
import org.robolectric.annotation.Config

@RunWith(RobolectricTestRunner::class)
@Config(sdk = [34])
class SimulatedEditorTest {
    @Test fun serviceDeliversIntoProcessOwnedEditor() {
        checkOwnedEditor(RuntimeEnvironment.getApplication())
    }
}
