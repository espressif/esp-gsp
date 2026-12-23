import initialize, { Compiler, capabilitiesJson, schemaJson } from "../pkg/gspc_wasm.js";

let initialization;

function failure(code, message, Ctor = Error) {
  return Object.assign(new Ctor(message), { code });
}

function plainObject(value, label) {
  if (value === null || typeof value !== "object" || Array.isArray(value)) {
    throw new TypeError(`${label} must be an object`);
  }
}

/** Initialize once per JS realm. Each returned compiler owns an isolated project.
 * Supply wasm bytes/Module explicitly in Node; browsers use the adjacent file. */
export async function createCompiler({ wasm, limits } = {}) {
  if (limits !== undefined) plainObject(limits, "compiler limits");
  initialization ??= initialize(wasm === undefined ? undefined : { module_or_path: wasm })
    .catch(error => { initialization = undefined; throw error; });
  const { memory } = await initialization;
  const compiler = limits ? Compiler.withLimits(JSON.stringify(limits)) : new Compiler();
  const maxInputBytes = limits?.maxInputBytes ?? 64 * 1024 * 1024;
  let disposed = false;
  const alive = () => { if (disposed) throw new Error("GSPC compiler has been disposed"); };
  const pathArgument = path => {
    if (typeof path !== "string" || path.length > 4096) {
      throw failure("GSPC-PATH", "file path must be a string of at most 4096 bytes", TypeError);
    }
  };
  const optionalPath = value => {
    if (value !== undefined && value !== null) pathArgument(value);
    return value ?? undefined;
  };
  const textArgument = (value, label) => {
    if (typeof value !== "string") throw new TypeError(`${label} must be a string`);
    if (value.length > maxInputBytes || new TextEncoder().encode(value).byteLength > maxInputBytes) {
      throw failure("GSPC-LIMIT", `${label} exceeds the input-byte budget`, RangeError);
    }
  };
  const store = (path, bytes) => {
    pathArgument(path);
    if (bytes.byteLength > maxInputBytes) {
      throw failure("GSPC-LIMIT", "file exceeds the input-byte budget", RangeError);
    }
    compiler.validateFile(path, bytes.byteLength);
    compiler.setFile(path, bytes);
  };
  return {
    capabilities: JSON.parse(capabilitiesJson()),
    schema: () => { alive(); return JSON.parse(schemaJson()); },
    setFile(path, bytes) {
      alive();
      if (!(bytes instanceof Uint8Array)) throw new TypeError("file content must be Uint8Array");
      store(path, bytes);
    },
    setText(path, text) {
      alive();
      textArgument(text, "file content");
      store(path, new TextEncoder().encode(text));
    },
    removeFile(path) { alive(); pathArgument(path); return compiler.removeFile(path); },
    clear() { alive(); compiler.clear(); },
    cacheStats() {
      alive();
      return { ...JSON.parse(compiler.cacheStats()), linearMemoryBytes: memory.buffer.byteLength };
    },
    clearCache() { alive(); compiler.clearCache(); },
    configureCache({ imageBytes, fontBytes } = {}) {
      alive();
      for (const value of [imageBytes, fontBytes]) {
        if (value !== undefined && (!Number.isInteger(value) || value < 0 || value > 0xffffffff))
          throw failure("GSPC-LIMIT", "cache budgets must fit an unsigned 32-bit integer", RangeError);
      }
      compiler.configureCache(imageBytes, fontBytes);
    },
    compileAssets(options) {
      alive();
      plainObject(options, "asset compile options");
      const result = compiler.compileAssets(JSON.stringify(options));
      try { return { ...JSON.parse(result.summary), bundle: result.takeBundle() }; }
      finally { result.free(); }
    },
    bundleInfo(bytes) {
      alive();
      if (!(bytes instanceof Uint8Array)) throw new TypeError("bundleInfo expects Uint8Array");
      if (bytes.byteLength > maxInputBytes)
        throw failure("GSPC-LIMIT", "bundle exceeds the input-byte budget", RangeError);
      return JSON.parse(compiler.bundleInfo(bytes));
    },
    compile(options) {
      alive();
      plainObject(options, "compile options");
      const result = compiler.compile(JSON.stringify(options));
      try {
        const summary = JSON.parse(result.summary);
        const files = new Map();
        for (let i = 0; i < result.fileCount; i++) files.set(result.filePath(i), result.takeFile(i));
        return { ...summary, bundle: result.takeBundle(), files };
      } finally { result.free(); }
    },
    authoringSemantics({ text, path, componentsDir } = {}) {
      alive();
      textArgument(text, "authoring text");
      return JSON.parse(compiler.authoringSemantics(text, optionalPath(path), optionalPath(componentsDir)));
    },
    authoringDependencies({ text, path, componentsDir } = {}) {
      alive();
      textArgument(text, "authoring text");
      return JSON.parse(compiler.authoringDependencies(text, optionalPath(path), optionalPath(componentsDir)));
    },
    authoringVerify({ text, candidate, sourceVersion, path, componentsDir } = {}) {
      alive();
      if (typeof text !== "string" || typeof candidate !== "string" || typeof sourceVersion !== "string") {
        throw new TypeError("authoring verification requires text, candidate, and sourceVersion strings");
      }
      textArgument(text, "authoring text");
      textArgument(candidate, "authoring candidate");
      return JSON.parse(compiler.authoringVerify(text, candidate, sourceVersion, optionalPath(path), optionalPath(componentsDir)));
    },
    authoringDetach({ text, sourceVersion, index, path, componentsDir } = {}) {
      alive();
      if (typeof text !== "string" || typeof sourceVersion !== "string" || !Number.isSafeInteger(index) || index < 0 || index > 0xffffffff) {
        throw new TypeError("authoring detach requires text, sourceVersion, and a nonnegative index");
      }
      textArgument(text, "authoring text");
      return JSON.parse(compiler.authoringDetach(text, sourceVersion, index, optionalPath(path), optionalPath(componentsDir)));
    },
    inspectAsset({ path, validate = false } = {}) {
      alive();
      pathArgument(path);
      if (typeof validate !== "boolean") throw new TypeError("asset validate must be a boolean");
      const asset = JSON.parse(compiler.inspectAsset(path, validate));
      if (asset.available === false) throw failure("GSPC-UNSUPPORTED-ASSET", asset.reason);
      return asset;
    },
    fontTextInfo({ path, text, fontSize } = {}) {
      alive();
      pathArgument(path);
      textArgument(text, "font measurement text");
      if (!Number.isInteger(fontSize) || fontSize < 1 || fontSize > 255) {
        throw failure("GSPC-REQUEST", "fontSize must be an integer in 1..255", RangeError);
      }
      return JSON.parse(compiler.fontTextInfo(path, text, fontSize));
    },
    dispose() { if (!disposed) { compiler.free(); disposed = true; } },
  };
}
