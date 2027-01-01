# Sulfur cube — 50% glaze generator (26.4.1)

This opt-in experiment keeps the compatibility baseline untouched. The active delta initially contains **five approved material samples for both egg and bucket** (ten 16×16 sprites). Empty and unmatched contents retain the original vanilla model. The earlier A/B bucket alternatives under `design-samples/` are historical only; the widened B silhouette is not used.

![Approved 50% sample comparison](preview.png)

## Scope

- `all` (default): 1,153 registered IDs in the 26.4.1 block/item registry intersection, excluding air; includes the 346 survival-swallowable IDs and command-only blocks such as bedrock, barrier, command blocks.
- `survival`: 346 IDs in the existing `swallowable-archetypes.csv`.
- `items`: all 1,685 non-air registered items, including placeable items with different IDs from their block. This is a wider **experimental** scope, not a claim that all items are valid absorbed blocks in gameplay.
- `samples`: the five reference materials (oak planks, diamond block, TNT, blue ice, stone).
- `--extra-items <file>` adds a list of explicitly selected registered items outside the equal-ID intersection (e.g. `redstone` or `wheat_seeds`).

The exact 1,153 / 532 lists are included in compact form (`block-item-candidates.txt`, `other-item-candidates.txt`), integrity-checked against the version-pinned Misode registry exports. No download is needed for these scopes. The intersection is a reproducible candidate definition, **not** a Java class-level BlockItem inventory. To cover everything assignable as an item ID, including aliases and non-block items, choose `items`. Arbitrary components, stack sizes and custom data are not enumerated.

## Build (Windows PowerShell, repository root)

Use Python 3.9+ with Pillow and the **original Minecraft Java 26.4.1 client JAR**. For Prism Launcher the shared Minecraft library is commonly under `PrismLauncher/libraries/com/mojang/minecraft/26.4.1/`; locate the actual file on your machine. The generator checks the JAR's `version.json` and rejects other versions. It requires no credentials and does not modify the client JAR.

```powershell
$feature = 'ports/26.4.1/experiments/sulfur-cube'
python -m pip install -r "$feature/requirements.txt"
python "$feature/generate.py" --client-jar "C:/path/to/26.4.1-client.jar" --scope all --output "$feature/generated-all" --catalog
```

First review `generated-all/report.json`, `materials.csv` and `preview.png`. `--catalog` also creates paginated previews for every generated material. `approved_reference_pixel_match` reports whether the five reference materials in both forms still match the approved pixel hashes. Missing textures are recorded, not replaced by invented palettes. `matches_empty_in_one_or_both_forms` lists materials whose sampled region is indistinguishable from the empty sprite. Inspect duplicate materials and special model UVs as well. The report identifies the original texture chosen for every generated ID.

To stage and activate in one run, use a new output directory and add `--apply`:

```powershell
python "$feature/generate.py" --client-jar "C:/path/to/26.4.1-client.jar" --scope all --output "$feature/generated-final" --apply
python ports/26.4.1/build.py --feature sulfur-cube
```

If unresolved textures remain, `--apply` refuses to replace the active delta by default. Review or improve the texture resolver and rerun, or explicitly add `--allow-unresolved` to retain vanilla fallback for those IDs. This is a deliberate review gate, not a claim that full real-asset generation already passed. The generated `delta/` and `manifest.json` are compatible with the existing port build, and `--apply` updates only this experiment. The compatibility snapshot and other features are not modified. Staging output directories are ignored by Git.

For survival-only builds change `--scope all` to `--scope survival`. For the broader item scope use `--scope items`. Optional `--registries` accepts offline mcmeta item/block list files (`item.json`, `block.json` or `<registry>/data.json`); `--registry-from-assets` explicitly enables approximate candidate extraction from JAR filenames instead of the checked-in lists.

## Design and material resolution

- Original vanilla 16×16 egg/bucket silhouette and alpha channel are unchanged. Original bucket eye pixels and all pixels outside the stencil are preserved.
- Center blend is 50% shell / 50% material on opaque source pixels. Surrounding shell opacity remains 57/82% (egg) or 65/85% (bucket); genuine bright highlights remain at least 88% shell. This is internal compositing, not changing the GUI sprite's alpha.
- Material is drawn from the actual vanilla item definition, inherited model textures and face references, blockstates, exact vanilla texture paths or specific entity UV regions for special cases. Default model variants are preferred. TNT uses its side. Planks retain seam pixels; other materials use nearest-neighbor sampling. Animated textures use a single frame; transparent pixels do not replace the shell. Grass/foliage tint is a representative vanilla colormap sample, not a biome-dependent simulation.
- A representative material face is not a full 3D render of stairs, plants, chests, banners, or other complex items. Same-material shapes can share an identical sprite; deduplication preserves the case for each ID. Special cases and visual quality still need review on real assets.
- No behavioral archetype color substitutes. No use of the widened bucket silhouette.

## Verification and runtime caveat

```powershell
python "$feature/test_generate.py"
```

Offline structural tests check registry counts, both masks, transparency, model inheritance, all scope sizes, deduplicated cases, manifests and references using **synthetic fixture materials**, not a full vanilla JAR. The ten committed sample sprites have also been compared pixel-for-pixel with the approved 50% samples using seven actual vanilla PNGs; all matched. The full genuine asset run is pending because the complete client JAR was unavailable in the authoring environment.

Each generated definition selects `minecraft:sulfur_cube_content` using a default count-one stack object `{ "id": "minecraft:..." }` and falls back to the vanilla model. The official change notes describe the component as an absorbed item, but the select property's exact ItemStack equality and codec still need a real 26.4.1 client test. Start with these commands before testing a full pack:

```mcfunction
/give @s minecraft:sulfur_cube_spawn_egg
/give @s minecraft:sulfur_cube_spawn_egg[minecraft:sulfur_cube_content={id:"minecraft:oak_planks"}]
/give @s minecraft:sulfur_cube_bucket[minecraft:sulfur_cube_content={id:"minecraft:oak_planks"}]
/give @s minecraft:sulfur_cube_spawn_egg[minecraft:sulfur_cube_content={id:"minecraft:diamond_block"}]
/give @s minecraft:sulfur_cube_bucket[minecraft:sulfur_cube_content={id:"minecraft:tnt"}]
```

After an all-scope build, also test `barrier`, `bedrock`, `command_block`, naturally captured cubes, and check the client log for resource errors. `test-commands.txt` contains one command per generated form and content plus empty fallback tests. No in-game verification has been performed here.

Sources: [MC Assets 26.4.1](https://mcasset.cloud/26.4.1), [vanilla assets](https://github.com/misode/mcmeta/tree/26.4.1-assets/assets/minecraft), [block registry](https://github.com/misode/mcmeta/blob/26.4.1-registries/block/data.json), [item registry](https://github.com/misode/mcmeta/blob/26.4.1-registries/item/data.json), [official sulfur cube component changelog](https://www.minecraft.net/en-us/article/minecraft-java-edition-26-2). The original Minecraft textures belong to Mojang; generated sprites are vanilla-derived, and the new generator code is MIT licensed under the port's LICENSE-code.txt. Visuals original notices are retained.
