import Foundation
import XCTest
import Fidetype

final class StreamTests: XCTestCase {
    private func lines(_ name: String) throws -> [String] {
        let file = try XCTUnwrap(Bundle.module.url(forResource: name, withExtension: nil,
                                                    subdirectory: "Vectors"))
        return try String(contentsOf: file, encoding: .utf8).split(whereSeparator: \.isNewline).map(String.init)
    }

    func testSharedStreamingVectors() throws {
        var stream: StreamValidator?
        var cases = 0
        for line in try lines("streaming.tsv") {
            let fields = line.split(separator: "\t", maxSplits: 1)
            XCTAssertEqual(fields.count, 2)
            let expected = fields[0]
            if expected == "case" {
                stream = try StreamValidator()
                cases += 1
                continue
            }
            let validator = try XCTUnwrap(stream)
            let actual: String
            do {
                actual = try validator.push(String(fields[1])).kind == .ignored ? "ignore" : "accept"
            } catch StreamError.native(3, let message) {
                actual = message.contains("TD-4") ? "refuse" : "refuse-header"
            }
            XCTAssertEqual(actual, String(expected), "Case \(cases)")
        }
        XCTAssertGreaterThanOrEqual(cases, 6)
    }

    func testSharedJSONLinesFiles() throws {
        let files = try lines("files.tsv")
        XCTAssertGreaterThanOrEqual(files.count, 31)
        for file in files {
            let fields = file.split(separator: "\t")
            let validator = try StreamValidator()
            var actual = "accept"
            do {
                for record in try lines(String(fields[1])) {
                    _ = try validator.push(record)
                }
            } catch StreamError.native(3, _) {
                actual = "reject"
            }
            XCTAssertEqual(actual, String(fields[0]), String(fields[1]))
        }
    }

    func testSparseRowAfterCloseAndErrors() throws {
        let records = try lines("v42-sparse-valid.jsonl")
        let validator = try StreamValidator()
        XCTAssertEqual(try validator.push(records[0]).vocabularySize, 28)
        let row = try XCTUnwrap(validator.push(records[1]).row)
        XCTAssertEqual(try validator.push(#"{"type":"end"}"#).kind, .end)
        validator.close()
        validator.close()
        XCTAssertThrowsError(try validator.push(records[0])) { error in
            guard case StreamError.closed = error else { return XCTFail("Expected closed") }
        }
        XCTAssertEqual(row.count, 28)
        XCTAssertEqual(exp(row[0]), 0.6, accuracy: 1e-6)
        XCTAssertEqual(exp(row[2]), 0.1 / 26, accuracy: 1e-6)

        let invalid = try lines("v43-sparse-unnormalised.jsonl")
        let second = try StreamValidator()
        _ = try second.push(invalid[0])
        XCTAssertThrowsError(try second.push(invalid[1])) { error in
            guard case StreamError.native(3, _) = error else { return XCTFail("Expected invalid frame") }
        }
        XCTAssertThrowsError(try second.push(Data([0xff]))) { error in
            guard case StreamError.native(2, _) = error else { return XCTFail("Expected invalid UTF-8") }
        }
        XCTAssertThrowsError(try second.push(Data([0]))) { error in
            guard case StreamError.embeddedNul = error else { return XCTFail("Expected embedded NUL") }
        }
    }
}
