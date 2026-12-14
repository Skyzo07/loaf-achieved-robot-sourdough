# Loaf Achieved

A tiny, earnest kitchen robot — apron and face dusted white, chef hat sliding
off, one glowing eye squinting with pride — hoists its first sourdough overhead
on a tilting board. The loaf is hilariously lopsided: a proud dome on the left,
a sagging droop sliding off the right edge, tremble lines at the robot's hands
because the thing is *heavy*. A tipped flour sack, a flour handprint on the
apron, and floury footprints document the fight it lost.

`main.py` is pure Python stdlib: a small SDF rasterizer (ellipses, rounded
rects, capsules, organic blobs, radial glows) paints gradient-shaded shapes
with soft shadows and highlights for a warm 3D-animated-film feel, then writes
a 1024x1024 PNG to `/output/entry.png` (~3 s, ~225 KB).

Run: `python3 main.py`
