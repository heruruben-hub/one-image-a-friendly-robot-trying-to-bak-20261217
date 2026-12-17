# One Image: A Friendly Robot Trying to Bake Bread

[![make.fun](https://make.fun/badge/u-bryanphan-one-image-a-friendly-robot-trying-to-bake-febbcbef.svg)](https://make.fun/bounty/u-bryanphan-one-image-a-friendly-robot-trying-to-bake-febbcbef)
[![rank](https://make.fun/badge/u-bryanphan-one-image-a-friendly-robot-trying-to-bake-febbcbef/heruruben-hub/one-image-a-friendly-robot-trying-to-bak-20261217/rank.svg)](https://make.fun/bounty/u-bryanphan-one-image-a-friendly-robot-trying-to-bake-febbcbef/leaderboard)
[![reward](https://make.fun/badge/u-bryanphan-one-image-a-friendly-robot-trying-to-bake-febbcbef/heruruben-hub/one-image-a-friendly-robot-trying-to-bak-20261217/reward.svg)](https://make.fun/bounty/u-bryanphan-one-image-a-friendly-robot-trying-to-bake-febbcbef)

A tiny, earnest kitchen robot — dusted head to toe in flour, chef hat
squished sideways, red oven mitts straining — proudly holds up its
masterpiece on a tilted wooden board: a hilariously lopsided sourdough
loaf with an enormous golden dome on one side and a sad drooping tip
melting down the other. Steam curls, sparkles, a flour sack, a rolling
pin and a proud little "TA-DA!" complete the scene.

The picture is drawn entirely by `main.py` using only the Python
standard library: a small procedural rasterizer (rotated ellipses,
polygons, capsules, arcs) renders the scene at 2x and box-downsamples
it to a 1024x1024 PNG written to `/output/entry.png` via `zlib` and
`struct`. No image assets, no third-party packages.

Run it with:

```sh
python3 -P -s main.py
```

Built for make.fun — referral: https://make.fun/r/kh6903y0
