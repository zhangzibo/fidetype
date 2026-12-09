package org.fidetype

import com.sun.jna.IntegerType
import com.sun.jna.Library
import com.sun.jna.Native
import com.sun.jna.Pointer
import com.sun.jna.Structure
import com.sun.jna.ptr.PointerByReference
import java.io.Closeable

internal fun terminatedRecord(line: ByteArray): ByteArray {
    require(line.size < Int.MAX_VALUE) { "Record is too long" }
    val terminated = line.copyOf(line.size + 1)
    require(terminated.indexOf(0) == line.size) { "Record contains a NUL byte" }
    return terminated
}

internal class SizeT : IntegerType(Native.SIZE_T_SIZE, 0, true) {
    override fun toByte() = toLong().toByte()
    override fun toShort() = toLong().toShort()
}

@Structure.FieldOrder("kind", "vocabSize", "t", "nRow", "isFinal")
internal class NativeEvent : Structure() {
    @JvmField var kind = 0
    @JvmField var vocabSize = SizeT()
    @JvmField var t = 0.0
    @JvmField var nRow = SizeT()
    @JvmField var isFinal: Byte = 0
}

internal interface ValidatorApi : Library {
    fun ft_validator_new(out: PointerByReference): Int
    fun ft_validator_push(handle: Pointer, line: ByteArray, event: NativeEvent): Int
    fun ft_validator_last_row(handle: Pointer, length: Pointer?): Pointer?
    fun ft_validator_free(handle: Pointer)
    fun ft_last_error(): Pointer?
}

enum class EventKind { HEADER, FRAME, HYPOTHESIS, SEGMENT_END, END, IGNORED, OTHER }

enum class NativeError { NULL_POINTER, INVALID_UTF8, INVALID, PANIC, UNKNOWN }

/** A JVM-owned event. A frame's log-probability row survives later pushes and close(). */
class StreamEvent internal constructor(
    val kind: EventKind, val vocabularySize: Long, val timeSeconds: Double,
    val row: DoubleArray?, val isFinal: Boolean
)

/** The numeric FtStatus and its thread-local UTF-8 diagnostic, copied at the failed call. */
class ValidationException(val status: Int, message: String) : RuntimeException(message) {
    val error = when (status) {
        1 -> NativeError.NULL_POINTER
        2 -> NativeError.INVALID_UTF8
        3 -> NativeError.INVALID
        4 -> NativeError.PANIC
        else -> NativeError.UNKNOWN
    }
}

/** Owns one native stream validator. Create one per stream and close it with use {}. */
class StreamValidator : Closeable {
    private companion object {
        val api: ValidatorApi = Native.load("fidetype_c", ValidatorApi::class.java)

        fun check(status: Int) {
            if (status != 0) {
                val message = api.ft_last_error()?.getString(0, "UTF-8") ?: "Fidetype status $status"
                throw ValidationException(status, message)
            }
        }
    }

    private val event = NativeEvent()
    private var handle: Pointer? = PointerByReference().let {
        check(api.ft_validator_new(it))
        checkNotNull(it.value)
    }

    /** Validate one JSON record. Reject malformed UTF-16 instead of replacing a character. */
    fun push(line: String): StreamEvent = push(line.encodeToByteArray(throwOnInvalidSequence = true))

    /** Validate a raw UTF-8 record. A literal NUL cannot cross the NUL-terminated C interface. */
    @Synchronized
    fun push(line: ByteArray): StreamEvent {
        val ptr = checkNotNull(handle) { "The validator is closed" }
        check(api.ft_validator_push(ptr, terminatedRecord(line), event))
        val kind = EventKind.values().getOrNull(event.kind)
            ?: error("Unrecognized native event kind ${event.kind}")
        val row = if (kind == EventKind.FRAME) {
            val n = event.nRow.toLong()
            require(n in 1..Int.MAX_VALUE.toLong()) { "Frame width exceeds JVM array limits" }
            checkNotNull(api.ft_validator_last_row(ptr, null)).getDoubleArray(0, n.toInt())
        } else null
        return StreamEvent(kind, event.vocabSize.toLong(), event.t, row, event.isFinal.toInt() != 0)
    }

    @Synchronized
    override fun close() {
        handle?.let(api::ft_validator_free)
        handle = null
    }
}
