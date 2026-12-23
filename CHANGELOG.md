# Changelog

## 0.3

* New native effects unit, `fx.cpp`: particles, lightning, trails, magic circles, portals, shields, rubble and the post-shader stack.
* New modules: `director.py`, `rigs.py`, `clips.py`, `particles.py`, `shaders.py`, `stages.py`.
* Seven films in `scenes/` and twelve short effect scenes in `scenes/effects/`.
* `world.cpp` uses a sparse brick grid and a bounding volume hierarchy. The original film renders 2.2 times faster and a 24-actor scene 10.7 times faster on the test machine.
* New commands: `list` and `bench`.
* MP4 encoding runs beside rendering.
* The native library name now includes the processor features, so a copied folder rebuilds itself on a different machine.

Scenes from 0.2 render without changes.
