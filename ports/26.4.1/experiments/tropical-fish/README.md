# Tropical fish — review branch

Opt-in delta from Batch Preview: 3,072 captured-bucket combinations, 3,072 spawn-bucket combinations, and 3,072 spawn-egg combinations. The delta includes the associated atlas resolver changes. The captured-bucket appearance is intended to be preserved; the prior implementation pre-generates its color layers rather than relying on runtime palette generation. The spawn forms are provisional and require comparison with actual vanilla and original Visuals source textures; no final design approval or in-game validation is claimed.

The default build remains the original compatibility port. See earlier prototype generator `research/redesign_visuals_fish.py` for design history; it is not the deterministic build entrypoint and requires earlier inputs.
