const levels = ["core", "trust-ready", "provenance"];
const encoder = new TextEncoder();
const decoder = new TextDecoder("utf-8", { fatal: true });

/** Load a locally built fidetype_wasm.wasm from its bytes. */
export async function createStreamChecker(wasmBytes) {
  const module = await WebAssembly.compile(wasmBytes);
  const { exports: core } = await WebAssembly.instantiate(module);
  return {
    /** Run the Rust file checks on UTF-8 JSON Lines. The returned report is owned by the caller. */
    checkJsonLines(input, level = "core") {
      const tier = levels.indexOf(level);
      if (tier < 0) throw new RangeError("Expected core, trust-ready or provenance");
      const bytes = typeof input === "string" ? encoder.encode(input) : input;
      if (!(bytes instanceof Uint8Array)) throw new TypeError("Expected JSON Lines text or Uint8Array");
      if (bytes.byteLength > 0xffffffff) throw new RangeError("Input exceeds WebAssembly address space");
      const address = core.prepare_input(bytes.byteLength) >>> 0;
      if (!address && bytes.byteLength) throw new RangeError("Cannot allocate input in WebAssembly memory");
      new Uint8Array(core.memory.buffer, address, bytes.byteLength).set(bytes);
      const success = core.check_json_lines(tier);
      // The validator can grow linear memory, so acquire a fresh view for the result.
      const result = new Uint8Array(core.memory.buffer, core.output_ptr() >>> 0, core.output_len() >>> 0);
      const text = decoder.decode(result);
      if (!success) throw new Error(text);
      return JSON.parse(text);
    },
  };
}
