// Read the SDK's built declarations using its locked TypeScript compiler.
const fs = require("node:fs");
const path = require("node:path");
const { createRequire } = require("node:module");
const sdk = path.resolve(process.argv[2]);
const manifest = path.join(sdk, "package.json");
const sdkRequire = createRequire(path.resolve(__dirname, "../../sdk/typescript/package.json"));
const ts = sdkRequire("typescript");
const entries = Object.entries(JSON.parse(fs.readFileSync(manifest, "utf8")).exports);
const result = {};
const declarations = new Map();
for (const [name, target] of entries) {
  if (name === "./package.json" && target === "./package.json") {
    result[name] = "json";
    continue;
  }
  if (!target.types) throw new Error(`Missing declaration entry for ${name}`);
  declarations.set(name, path.resolve(sdk, target.types));
}
const program = ts.createProgram([...declarations.values()], {
  module: ts.ModuleKind.NodeNext, moduleResolution: ts.ModuleResolutionKind.NodeNext,
  target: ts.ScriptTarget.ES2020, skipLibCheck: false, strict: true,
  types: ["node"], typeRoots: [path.dirname(path.dirname(sdkRequire.resolve("@types/node/package.json")))],
});
const errors = ts.getPreEmitDiagnostics(program);
if (errors.length) throw new Error(ts.formatDiagnostics(errors, {
  getCurrentDirectory: () => sdk, getCanonicalFileName: s => s, getNewLine: () => "\n",
}));
const checker = program.getTypeChecker();
function visit(module, prefix, ancestors, typeOnly = false) {
  for (const symbol of checker.getExportsOfModule(module)) {
    const key = prefix + "::" + symbol.getName();
    const alias = symbol.flags & ts.SymbolFlags.Alias;
    const target = alias ? checker.getAliasedSymbol(symbol) : symbol;
    const onlyType = typeOnly || (alias && checker.getTypeOnlyAliasDeclaration(symbol));
    const meaning = [];
    if (!onlyType && (target.flags & ts.SymbolFlags.Value)) meaning.push("value");
    if (target.flags & ts.SymbolFlags.Type) meaning.push("type");
    if (target.flags & ts.SymbolFlags.Namespace) meaning.push("namespace");
    result[key] = meaning.join("+") || "type";
    if (target.flags & ts.SymbolFlags.Module && !ancestors.has(target)) {
      visit(target, key, new Set([...ancestors, target]), !!onlyType);
    }
  }
}
for (const [name, file] of declarations) {
  const module = checker.getSymbolAtLocation(program.getSourceFile(file));
  result[name] = "entry";
  visit(module, name, new Set([module]));
}
console.log(JSON.stringify(result));
