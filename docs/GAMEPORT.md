# Game porting commands

Run `uie gameport list` to see the installed commands. Use `uie gameport NAME INPUT` for a JSON report. Commands that create files take `--out NEW_FILE` and refuse to overwrite an existing file. During development use `cargo run --locked -- gameport list` or run `python3 skills/universal-intelligence-engine/scripts/gameport.py list`.

| Command | Supported input and output |
| --- | --- |
| EngineDetect | APK/ZIP entry names identify candidate Unity, Unreal and Godot runtimes. A Unity ProjectVersion.txt supplies a declared version. Archive matches alone leave version unknown. Run separately on the base APK and ABI splits. |
| BinaryAnalyzer | UIE static investigation report with digest, format metadata and supported section tables. |
| AssemblyAnalyzer | Raw WebAssembly expression bytes. Supports one-byte signed i32.const, i32.add/sub/mul, and end. Returns offsets and instructions. |
| DecompilerEngine | Same expression format. Produces wrapping integer pseudocode. No full Wasm modules or native ARM/x86 decompilation. |
| SourceReconstructor | Python source to a normalised Python file via its syntax tree. Requires source. |
| RustTranslator | Integer literals and arithmetic expressions to a Rust function with explicit wrapping i64 semantics. |
| TypeRecovery | JSON array of records to observed field types and counts of missing fields. |
| DependencyMapper | package.json to direct dependency edges with ranges and scope. Does not resolve transitive versions. |
| AssetImporter | Copy an exported asset to a new file and report its SHA-256. |
| TextureConverter | Single-frame PNG, JPEG or WebP to RGBA PNG. Requires Pillow. |
| ModelConverter | Position-only triangular OBJ with positive indices to ASCII PLY. |
| AnimationConverter | JSON with gltf and rename keys. Renames nodes in an animated glTF 2 skeleton and preserves index-based animation targets. Keep external buffers at the same relative paths. Does not retarget poses between different skeletons. |
| ShaderTranslator | A constant GLSL vec4 expression to a WGSL fragment shader. |
| SceneRebuilder | JSON nodes with name, optional earlier parent index and optional translation to a glTF transform hierarchy. Meshes and materials are outside this format. |
| PhysicsTranslator | JSON boxes with size_cm and center_cm vectors to box dimensions and offsets in metres. |
| GameplayMapper | Ordered JSON array of state names to observed transition counts. |
| UIRebuilder | JSON widgets with kind (button or label) and text to a static HTML file. |
| BehaviourValidator | JSON reference and ported event arrays to first differing position and lengths. |
| AndroidBuilder | An existing, trusted cargo-apk Android project's Cargo.toml. Runs cargo apk build --release; the project build can execute code. Requires cargo-apk, the Android SDK, NDK and relevant Rust targets. |
| ReconstructionVerifier | JSON reference and ported objects mapping relative names to lowercase SHA-256 digest strings. Counts exact matches and lists changes. Does not measure visual similarity. |

## Examples

```sh
uie gameport EngineDetect split_config.arm64_v8a.apk
uie gameport ModelConverter triangle.obj --out triangle.ply
uie gameport TextureConverter ground.webp --out ground.png
uie gameport AndroidBuilder ./my-android-game/Cargo.toml
```

For a reproducible gameplay check, save the following as `events.json` and run
`uie gameport BehaviourValidator events.json`.

```json
{"reference":["idle","jump","land"],"ported":["idle","jump","idle"]}
```

The report gives first_difference 2 (the third event). This compares recorded events; it does not play the game. These commands do not automatically rebuild an APK, recover the original source, or verify a complete game port.

## AutomaticGameReconstruction (declarative scene export)

Generate a new Rust/Macroquad project from an explicit JSON scene you own. This is
a bounded 3D generator, not a general APK-to-source converter. It implements
box geometry, flight, box collisions, pickups, scoring, and keyboard/touch input.

```sh
python3 skills/universal-intelligence-engine/scripts/game_reconstruct.py --example > scene.json
uie gameport AutomaticGameReconstruction scene.json --out new-game
cd new-game
cargo test
cargo run
```

The scene uses schema 1, an ASCII title, spawn position, min/max bounds, speed,
blocks (position, size, rgba) and pickups (position, points). Coordinates are
three-element arrays in world units. Output must be a new directory. The
generator reports file hashes and explicitly marks compilation and equivalence
as unverified. Android packaging requires the separately installed Rust Android
toolchain. No arbitrary APK extraction, original source recovery, shader
reconstruction, networking or complete game equivalence is provided.
