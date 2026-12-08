import CFidetype
import Foundation

public enum StreamError: Error {
    case native(UInt32, String)
    case embeddedNul
    case closed
}

public enum EventKind: UInt32 {
    case header, frame, hypothesis, segmentEnd, end, ignored, other
}

public struct StreamEvent {
    public let kind: EventKind
    public let vocabularySize: Int
    public let timeSeconds: Double
    public let row: [Double]?
    public let isFinal: Bool
}

/// Owns one validator. Frame values and diagnostics belong to the caller.
public final class StreamValidator {
    private let lock = NSLock()
    private var handle: OpaquePointer?

    public init() throws {
        var newHandle: OpaquePointer?
        try Self.check(ft_validator_new(&newHandle))
        handle = newHandle
    }

    public func push(_ line: String) throws -> StreamEvent {
        try push(Data(line.utf8))
    }

    /// Validates a single UTF-8 record, including bytes supplied by a stream reader.
    public func push(_ bytes: Data) throws -> StreamEvent {
        lock.lock()
        defer { lock.unlock() }
        guard let handle else { throw StreamError.closed }
        guard !bytes.contains(0) else { throw StreamError.embeddedNul }
        var terminated = bytes
        terminated.append(0)
        var event = FtStreamEvent()
        try terminated.withUnsafeBytes { (buffer: UnsafeRawBufferPointer) in
            try Self.check(ft_validator_push(handle, buffer.bindMemory(to: CChar.self).baseAddress, &event))
        }
        let kind = EventKind(rawValue: UInt32(event.kind.rawValue)) ?? .other
        var row: [Double]?
        if kind == .frame {
            var values = Array(repeating: 0.0, count: event.n_row)
            try values.withUnsafeMutableBufferPointer { buffer in
                try Self.check(ft_validator_copy_last_row(handle, buffer.baseAddress, buffer.count))
            }
            row = values
        }
        return StreamEvent(kind: kind, vocabularySize: event.vocab_size, timeSeconds: event.t,
                           row: row, isFinal: event.is_final)
    }

    public func close() {
        lock.lock()
        defer { lock.unlock() }
        if let handle { ft_validator_free(handle) }
        handle = nil
    }

    deinit { close() }

    private static func check(_ status: FtStatus) throws {
        guard status == FT_STATUS_OK else {
            let message = ft_last_error().map { String(cString: $0) } ?? "Native validation failed"
            throw StreamError.native(UInt32(status.rawValue), message)
        }
    }
}
