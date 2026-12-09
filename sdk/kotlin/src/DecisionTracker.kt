package org.fidetype

import com.sun.jna.Library
import com.sun.jna.Native
import com.sun.jna.Pointer
import com.sun.jna.Structure
import com.sun.jna.ptr.PointerByReference
import java.io.Closeable

enum class DecisionKind { COMMIT, OFFER, ASK, ABSTAIN, OFFER_WORDS, PREVIEW, INVALID, UNKNOWN }

/** Owned snapshot. Only a forwardable final text commit has forwardableText. */
class TrackedDecision internal constructor(
    val kind: DecisionKind, val profile: String, val forwardableText: String?,
    val offered: List<String>, val errors: List<String>, val warnings: List<String>
)

@Structure.FieldOrder("kind", "forward", "profile", "committed", "hasTick", "tick",
    "offered", "nOffered", "errors", "nErrors", "warnings", "nWarnings")
internal class NativeDecision : Structure() {
    @JvmField var kind = 0
    @JvmField var forward: Byte = 0
    @JvmField var profile: Pointer? = null
    @JvmField var committed: Pointer? = null
    @JvmField var hasTick: Byte = 0
    @JvmField var tick = 0.0
    @JvmField var offered: Pointer? = null
    @JvmField var nOffered = SizeT()
    @JvmField var errors: Pointer? = null
    @JvmField var nErrors = SizeT()
    @JvmField var warnings: Pointer? = null
    @JvmField var nWarnings = SizeT()
}

internal interface TrackerApi : Library {
    fun ft_tracker_new(out: PointerByReference): Int
    fun ft_tracker_push(handle: Pointer, line: ByteArray, result: NativeDecision): Int
    fun ft_handled_decision_free(result: NativeDecision)
    fun ft_tracker_free(handle: Pointer)
    fun ft_last_error(): Pointer?
}

/** One native tracker per ordered decision stream. Close with use {}. */
class DecisionTracker : Closeable {
    private companion object {
        val api: TrackerApi = Native.load("fidetype_c", TrackerApi::class.java)

        fun checkStatus(status: Int) {
            if (status != 0) throw ValidationException(status,
                api.ft_last_error()?.getString(0, "UTF-8") ?: "Fidetype status $status")
        }

        fun strings(pointer: Pointer?, count: SizeT): List<String> {
            val size = count.toLong()
            check(size in 0..Int.MAX_VALUE.toLong())
            return List(size.toInt()) { i ->
                checkNotNull(pointer).getPointer(i.toLong() * Native.POINTER_SIZE).getString(0, "UTF-8")
            }
        }
    }

    private var handle: Pointer? = PointerByReference().let {
        checkStatus(api.ft_tracker_new(it))
        checkNotNull(it.value)
    }

    fun push(line: String): TrackedDecision = push(line.encodeToByteArray(throwOnInvalidSequence = true))

    @Synchronized
    fun push(line: ByteArray): TrackedDecision {
        val ptr = checkNotNull(handle) { "The tracker is closed" }
        val value = NativeDecision()
        val status = api.ft_tracker_push(ptr, terminatedRecord(line), value)
        try {
            checkStatus(status)
            val kind = DecisionKind.values().getOrNull(value.kind) ?: DecisionKind.UNKNOWN
            val profile = checkNotNull(value.profile).getString(0, "UTF-8")
            val text = if (value.forward.toInt() != 0 && kind == DecisionKind.COMMIT && profile == "text")
                value.committed?.getString(0, "UTF-8") else null
            return TrackedDecision(kind, profile, text, strings(value.offered, value.nOffered),
                strings(value.errors, value.nErrors), strings(value.warnings, value.nWarnings))
        } finally {
            api.ft_handled_decision_free(value)
        }
    }

    @Synchronized
    override fun close() {
        handle?.let(api::ft_tracker_free)
        handle = null
    }
}
