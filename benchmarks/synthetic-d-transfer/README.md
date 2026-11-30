# Synthetic D transfer fixtures

Version 1 crosses two new composition-to-phase maps with two independently drawn property functions in each split. All eight libraries share the original D grid and fixed diffraction fingerprints. The generated file order and row IDs match the Stage 1 archive.

From this folder, run the following in the factory's Python environment after staging the original archive with the Stage 1 preparation command.

```powershell
python generate.py
```

The generator verifies the original archive digest and only accepts identical bytes when run again at an existing output path. An optional `--output` chooses a separate fixture directory. No optimizer is invoked.

The [fixture manifest](runs/input/manifest.json) records all split seeds, paths, and checksums. Each library references the common candidate and channel table, its map's XRD array, and its evaluator-only property and phase truth. Candidate ID is the zero-based row index. The [generator provenance](runs/input/generator-provenance.json) records the version 1 source hashes. The generated inputs remain under the ignored `runs/` path.

The development split is paused for BO because one pair was too similar after translation under the recorded threshold. The holdback split passed its geometry checks. Keep its evaluator contents out of development and tuning. See the [transfer design](../../plans/P4-synthetic-D-transfer-design.md) for the comparison and approval boundary.

## Qualified development replacement v2

Run `python qualify_development.py` to reproduce the first passing v2 development family. Use the [v2 manifest](runs/transfer-v2/manifest.json) for future planning. It points to four qualified development libraries and the four original holdback libraries. The [qualification note](../../plans/P4-synthetic-D-transfer-development-v2.md) records the retained attempts and factory review.
