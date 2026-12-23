export interface Diagnostic {
  code: string;
  message: string;
  severity: "error" | "warning" | "information" | "hint";
  file: string | null;
  range: { start: { line: number; character: number }; end: { line: number; character: number } } | null;
  [key: string]: unknown;
}

export interface MemoryLimits {
  maxFiles?: number;
  maxInputBytes?: number;
  maxOutputBytes?: number;
}

export interface CompileOptions {
  scenes: string[];
  /** Request-local scene source replacements; keys are project-relative scene paths. */
  sceneOverrides?: Record<string, string>;
  /** Include editable authoring geometry for each compiled scene. Defaults to false. */
  authoringGeometry?: boolean;
  componentsDir?: string;
  /** Complete validated Profile snapshot, using the compiler's snake_case fields. */
  profile?: Record<string, unknown>;
  profilePath?: string;
  pixelFormat?: "rgb565" | "rgb888" | "argb8888";
  /** Explicit compile/runtime cache override; omission preserves runtime auto-sizing. */
  imageCacheBytes?: number;
  symbol?: string;
  deployable?: boolean;
  generateFiles?: boolean;
  debug?: boolean;
  inspect?: boolean;
  passes?: { occlusion_cull: boolean; redundant_fill_cull: boolean; rect_merge: boolean; static_bake: boolean };
  slots?: {
    list_max_slots: number; list_text_slots: number; instance_states_per_slot: number;
    max_dynamic_image_targets: number; max_font_packs: number;
  };
  projectLimits?: {
    scene_count: number; list_count: number; list_max_slots: number; list_text_slots: number;
    text_slots: number; dynamic_image_slots: number; component_instances: number;
    stack_view_max_depth: number; glyph_run_slots: number; instance_states_per_slot: number;
    asset_anims: number;
  };
  localization?: { catalog: string; locale: string; fallback_locale?: string | null; strict: boolean };
}

export interface AuthoringOptions { text: string; path?: string; componentsDir?: string }
export interface AuthoringVerifyOptions extends AuthoringOptions {
  candidate: string;
  sourceVersion: string;
}
export interface AuthoringDetachOptions extends AuthoringOptions {
  sourceVersion: string;
  index: number;
}
export interface InspectAssetOptions { path: string; validate?: boolean }
export interface FontTextInfoOptions { path: string; text: string; fontSize: number }
export interface FontTextLine {
  advance_width: number;
  ink_bounds: { x: number; y: number; w: number; h: number } | null;
}
export interface FontTextInfo {
  kind: "font";
  measurement: {
    schema_version: 1;
    layout: "unwrapped_lines";
    font_size: number;
    ascent: number;
    descent: number;
    line_height: number;
    width: number;
    height: number;
    lines: FontTextLine[];
    missing_codepoints: number[];
  };
}

export interface SceneGeometry {
  sceneIndex: number;
  path: string;
  authoringGeometry: unknown[];
}

export interface Compilation {
  success: boolean;
  sceneCount: number;
  diagnostics: Diagnostic[];
  apiJson: Record<string, unknown>;
  sceneGeometry?: SceneGeometry[];
  bundle: Uint8Array;
  files: Map<string, Uint8Array>;
}

export interface AssetCompileOptions {
  manifestPath: string;
  profile: Record<string, unknown>;
  symbol: string;
}
export interface AssetOutput {
  report: Record<string, unknown>;
  bundle: Uint8Array;
  header: string;
  dependencies: string[];
  assets: Array<{ name: string; id: number; firstMember: number; memberCount: number; width: number; height: number }>;
}

export interface CacheBudget { imageBytes?: number; fontBytes?: number }
export interface CacheStats {
  images: { entries: number; payloadBytes: number; maxPayloadBytes: number; [key: string]: number };
  fonts: { entries: number; payloadBytes: number; maxPayloadBytes: number; maxEntries: number };
  linearMemoryBytes: number;
}

export interface Compiler {
  readonly capabilities: {
    apiVersion: 1;
    compilerVersion: string;
    buildCommit: string;
    compilerFeatures: Record<string, unknown>;
    formats: Record<string, { major: number; minor: number }>;
    formatVariants: Record<string, unknown>;
    requirementsVersion: number;
    gmdRuntimeAbi: { major: number; minor: number };
    localization: true; compileAssets: true; bundleInfo: true;
    config: { schema_version: number; abi_version: number };
    memoryProjects: true; multiScene: true; generatedFiles: true; videoImport: false;
    authoringGeometry: true; sceneOverrides: true; authoring: true;
  };
  schema(): Record<string, unknown>;
  setFile(path: string, bytes: Uint8Array): void;
  setText(path: string, text: string): void;
  removeFile(path: string): boolean;
  clear(): void;
  cacheStats(): CacheStats;
  configureCache(budget: CacheBudget): void;
  clearCache(): void;
  compileAssets(options: AssetCompileOptions): AssetOutput;
  bundleInfo(bytes: Uint8Array): Record<string, unknown>;
  compile(options: CompileOptions): Compilation;
  authoringSemantics(options: AuthoringOptions): Record<string, unknown>;
  authoringDependencies(options: AuthoringOptions): string[];
  authoringVerify(options: AuthoringVerifyOptions): Record<string, unknown>;
  authoringDetach(options: AuthoringDetachOptions): Record<string, unknown>;
  inspectAsset(options: InspectAssetOptions): Record<string, unknown>;
  fontTextInfo(options: FontTextInfoOptions): FontTextInfo;
  dispose(): void;
}

/** Send init before any other valid request to select limits. It returns capabilities. */
export type WorkerRequest = { id: number | string } & (
  | { method: "init"; params?: { limits?: MemoryLimits } }
  | { method: "setFile"; params: { path: string; bytes: Uint8Array } }
  | { method: "setText"; params: { path: string; text: string } }
  | { method: "removeFile"; params: { path: string } }
  | { method: "compileAssets"; params: AssetCompileOptions }
  | { method: "bundleInfo"; params: { bytes: Uint8Array } }
  | { method: "compile"; params: CompileOptions }
  | { method: "authoringSemantics"; params: AuthoringOptions }
  | { method: "authoringDependencies"; params: AuthoringOptions }
  | { method: "authoringVerify"; params: AuthoringVerifyOptions }
  | { method: "authoringDetach"; params: AuthoringDetachOptions }
  | { method: "inspectAsset"; params: InspectAssetOptions }
  | { method: "fontTextInfo"; params: FontTextInfoOptions }
  | { method: "configureCache"; params: CacheBudget }
  | { method: "clearCache" | "cacheStats" | "clear" | "schema" | "capabilities" }
);

export type WorkerResponse =
  | { id: number | string; ok: true; result: Compilation | AssetOutput | CacheStats | FontTextInfo | string[] | boolean | Record<string, unknown> | undefined }
  | { id: number | string; ok: false; error: string; errorInfo: {code: string; message: string; path?: string} };

export function createCompiler(options?: { wasm?: BufferSource | WebAssembly.Module; limits?: MemoryLimits }): Promise<Compiler>;
