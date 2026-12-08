package org.fidetype.examples

import java.io.File
import java.io.IOException
import java.io.InputStreamReader
import java.nio.charset.CharacterCodingException
import kotlin.system.exitProcess
import org.fidetype.EventKind
import org.fidetype.NativeError
import org.fidetype.StreamValidator
import org.fidetype.ValidationException

fun main(args: Array<String>) {
    if (args.size != 1) {
        System.err.println("Usage: Validate <stream.jsonl>")
        exitProcess(2)
    }
    var lineNumber = 0
    var records = 0
    var frames = 0
    try {
        StreamValidator().use { validator ->
            InputStreamReader(File(args[0]).inputStream(), Charsets.UTF_8.newDecoder()).buffered().useLines { lines ->
                for (line in lines) {
                    lineNumber++
                    if (line.isBlank()) continue
                    val event = validator.push(line)
                    records++
                    if (event.kind == EventKind.FRAME) frames++
                }
            }
        }
        require(records > 0) { "The file contains no records" }
    } catch (e: ValidationException) {
        System.err.println("Line $lineNumber (native status ${e.status}): ${e.message}")
        exitProcess(if (e.error == NativeError.INVALID || e.error == NativeError.INVALID_UTF8) 1 else 2)
    } catch (e: IllegalArgumentException) {
        System.err.println("Line $lineNumber: ${e.message}")
        exitProcess(1)
    } catch (e: CharacterCodingException) {
        System.err.println("Input is not valid UTF-8")
        exitProcess(1)
    } catch (e: IOException) {
        System.err.println("Cannot read stream: ${e.message}")
        exitProcess(2)
    }
    println("Validated $records records, including $frames frames.")
}
