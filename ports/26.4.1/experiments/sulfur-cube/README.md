# Sulfur cube — review branch

Five revised egg sprites are integrated as an **opt-in** experiment; empty and unmatched stacks retain the vanilla egg. The bucket A/B alternatives are stored as review samples only, not active model overrides. The baseline bucket remains vanilla. The previous 13-archetype recolor implementation was deliberately not carried forward.

The CSV covers the 346 survival-swallowable blocks, not the complete command-accessible set. The block/item registry intersection of 1,153 is a candidate scope, not a validated complete set. Expand all valid command-accessible contents using real vanilla materials; do not use behavior-color substitutes. The component select's ItemStack encoding needs a client codec test. No client test performed.

Test syntax candidates (verify in game): `/give @s minecraft:sulfur_cube_spawn_egg[minecraft:sulfur_cube_content={id:"minecraft:oak_planks"}]` (replace id with diamond_block, tnt, blue_ice, stone). Plain `/give @s minecraft:sulfur_cube_spawn_egg` is the empty fallback. Vanilla-derived art is based on Minecraft 26.4.1. Original source: https://mcasset.cloud/26.4.1 and https://github.com/misode/mcmeta/tree/26.4.1-assets/assets/minecraft.
