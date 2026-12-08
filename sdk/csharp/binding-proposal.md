# Draft FEP — Managed bindings for the Rust-backed C ABI

| Field | Value |
|---|---|
| Status | Draft for review |
| Type | SDK implementation proposal |
| Created | 2026-12-07 |
| Scope | C# and Kotlin bindings. The NTS wire format and its validation rules stay with the existing specification. |

## Motivation

A Windows input application and an Android input method both need to check the same incoming stream. Two new implementations of the validation rules would need separate fixes for every rule change. The repository already exposes a C ABI over the Rust implementation. [Generated C header](../c/include/fidetype.h)

## Proposed interface

Use P/Invoke for C# and a small JNI bridge for Kotlin/Android. Both bindings would call the same C symbols. Begin with one disposable validator per stream and a push operation for each JSON event. Return the event kind, vocabulary size for headers, time and dense log probabilities for frames, and finality for hypotheses. Map a nonzero status and its immediate thread-local error message to a language exception. Keep one call at a time on each native handle.

For C#, use a safe handle for ownership and strict, NUL-terminated UTF-8 for input. Map C enums to 32-bit integers, `size_t` to pointer-sized unsigned integers, and C `bool` to a single byte. Copy borrowed frame rows before releasing the handle lock. The implementation in this folder exercises this contract on Windows x64.

For Kotlin, the proposed JNI layer would own an opaque validator per stream and expose `AutoCloseable`. It would encode standard UTF-8 explicitly, copy errors on the calling thread, and return a JVM-owned `DoubleArray` for each frame. JNI modified UTF-8 has different representations for NUL and non-BMP characters. Android ABIs, native packaging, lifecycle behavior and device tests need a separate implementation and review.

## Compatibility and checks

Use the published C header and a matching native build. Existing streams keep their current wire representation. Newer event handling follows the native validator. The managed packages would document the header revision and supported native binaries. Conformance tests should share public dense, sparse, invalid and Unicode records and check identical event kinds, row values and failure points. Test cleanup after rejection and double disposal on each supported runtime.

The first C# consumer reads JSON Lines. Further work includes categorical error and event parity across the full kit, stream readers and writers, semantic constants, decision tracking and trust decisions. Windows TSF and Android IME integration are application work. Platform coverage, packaging, compatibility policy and any release require separate review. This draft proposes no spec version or tag.
