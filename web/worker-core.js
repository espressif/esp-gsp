// One compiler and serial request queue per Worker. The transport supplies
// message delivery; compiler ownership and the wire protocol stay shared.
export function serveCompiler({ createCompiler, subscribe, postMessage }) {
  let compiler;
  let queue = Promise.resolve();
  const handlers = {
    setFile: (instance, params) => instance.setFile(params.path, params.bytes),
    setText: (instance, params) => instance.setText(params.path, params.text),
    removeFile: (instance, params) => instance.removeFile(params.path),
    cacheStats: instance => instance.cacheStats(),
    clearCache: instance => instance.clearCache(),
    configureCache: (instance, params) => instance.configureCache(params),
    clear: instance => instance.clear(),
    compileAssets: (instance, params) => instance.compileAssets(params),
    bundleInfo: (instance, params) => instance.bundleInfo(params.bytes),
    compile: (instance, params) => instance.compile(params),
    authoringSemantics: (instance, params) => instance.authoringSemantics(params),
    authoringDependencies: (instance, params) => instance.authoringDependencies(params),
    authoringVerify: (instance, params) => instance.authoringVerify(params),
    authoringDetach: (instance, params) => instance.authoringDetach(params),
    inspectAsset: (instance, params) => instance.inspectAsset(params),
    fontTextInfo: (instance, params) => instance.fontTextInfo(params),
    schema: instance => instance.schema(),
    capabilities: instance => instance.capabilities,
  };
  const initialize = options => {
    compiler ??= createCompiler(options).catch(error => { compiler = undefined; throw error; });
    return compiler;
  };
  subscribe(data => {
    queue = queue.then(async () => {
      const id = data?.id;
      try {
        if (!data || typeof data.method !== "string") throw new TypeError("request must contain a method");
        const { method, params = {} } = data;
        let result;
        if (method === "init") {
          if (!params || typeof params !== "object" || Array.isArray(params) || Object.keys(params).some(key => key !== "limits")) {
            throw new TypeError("init params must be an object containing only limits");
          }
          if (compiler) throw new Error("Worker is already initialized; recreate it to change limits");
          result = (await initialize({ limits: params.limits })).capabilities;
        } else {
          if (!Object.hasOwn(handlers, method)) throw new Error(`Unknown compiler method: ${method}`);
          result = handlers[method](await initialize(), params);
        }
        const transfer = result?.bundle ? [result.bundle.buffer, ...[...(result.files?.values() ?? [])].map(bytes => bytes.buffer)] : [];
        postMessage({ id, ok: true, result }, transfer);
      } catch (error) {
        const message = String(error?.message || error);
        const code = error?.code ?? (data?.method === "init" ? "GSPC-INIT" :
          error instanceof WebAssembly.RuntimeError ? "GSPC-WASM-TRAP" :
          error instanceof RangeError ? "GSPC-LIMIT" : "GSPC-REQUEST");
        const path = typeof data?.params?.path === "string"
          ? data.params.path
          : typeof data?.params?.manifestPath === "string"
            ? data.params.manifestPath
            : undefined;
        postMessage({ id, ok: false, error: message, errorInfo: { code, message, path } });
      }
    });
  });
}
