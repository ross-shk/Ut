# Qt differential testing

Qt is a test oracle only. Ut does not link to Qt.

## Refresh reviewed goldens

cmake -S tests/qt_diff/qt -B build/qt-diff/qt -DCMAKE_BUILD_TYPE=Release
cmake --build build/qt-diff/qt --config Release --parallel
python tools/qt_diff.py update --domain core --probe /absolute/path/to/qt_diff_qt
git diff -- tests/qt_diff/cases/core.json tests/qt_diff/golden/core.qt6.json

Review every changed result. Use `--allow-provenance-change` only after reviewing
an intentional Qt version/provenance update.

## Evaluate Ut without Qt installed

python tools/qt_diff.py run --domain core --backend headless
python tools/qt_diff.py run --domain core --backend headless --only urect.contains.last-inside-point

Logs and generated PL/I are under `build/qt-diff/core/`.

## Check live Qt without changing the golden

python tools/qt_diff.py verify-qt --domain core --probe /absolute/path/to/qt_diff_qt

## Seeded ephemeral differential fuzzing

python tools/qt_diff.py generate-cases --seed 20261229 --count 250 --out build/qt-diff/generated-core.json
python tools/qt_diff.py update --cases build/qt-diff/generated-core.json --golden build/qt-diff/generated-core.qt6.json --probe /absolute/path/to/qt_diff_qt
python tools/qt_diff.py run --cases build/qt-diff/generated-core.json --golden build/qt-diff/generated-core.qt6.json --backend headless

Generated cases and goldens are ephemeral files under `build/qt-diff/` and are
never committed wholesale. Promote minimized failures into `tests/qt_diff/cases/core.json`
and refresh the committed golden from Qt only after reviewing the input.

## Add an operation

1. Read the Ut procedure's spec semantics and preconditions.
2. Identify the Qt API with the same value semantics. Use QByteArray for
   byte-oriented UString operations; QString positions are UTF-16 code units.
3. Restrict cases to the valid shared domain. Keep Ut-only null, overflow, and
   allocation-failure assertions in ordinary PL/I tests.
4. Add a typed Qt result serializer and dispatch branch in `main.cpp`.
5. Add a direct Ut emitter with cleanup and exact assertions in `emit.py`.
6. Add curated edge cases, including empty, boundary, non-ASCII, and embedded-NUL
   inputs when the operation supports them.
7. Run `update`, review every result, then run `run` and `verify-qt`.

Never hide a divergence with a generic tolerance. Document intentional semantic
differences. Fix accidental differences in the spec/implementation through the
normal spec-first workflow. Do not mark a mismatch as expected merely to make CI
green.

## Platform-dependent behavior

Start with deterministic integers, bytes, rectangles, and RGB pixels. Fonts,
native widgets, anti-aliased painting, timers, networking, and floating-point
operations require separate platform/version-specific golden families and
comparison policies. Do not mix them into `core.qt6.json`.
