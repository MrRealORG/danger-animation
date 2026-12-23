# Danger Animation  /  Engine research

**Checked 23 December 2026.** The project is a standalone command-line renderer with an agent-editable scene. The studio should preserve the same source skin and performance across three looks. I interpreted the requested three as vanilla Java, a selected resource or shader pack, and a specific BBS film reference. Version 0.2 uses the uploaded Fuxion PNG, selected production files and the community block art credited in [ATTRIBUTION.md](ATTRIBUTION.md). The [MaizGyt channel](https://www.youtube.com/@MaizGyt) was inaccessible from this environment, so no claims about its production workflow or exact look are made here.

## The decision

Keep the camera, timeline, rig, lighting, scene format and frame evaluation inside Danger Animation. Use an MP4 for review. Character placements, gaze, expressions, animation keys and camera cuts stay in versioned JSON. A render should be reproducible at an arbitrary frame. This is what lets an agent correct one shot without performing mouse gestures or playing a game.

The current C++ kernel steps through the voxel grid, intersects rotated body parts, reads both layers of the supplied skin, tests directional shadows and traces a reflected water ray. Python evaluates the motion and controls sampling. The engine adds corner shading, fog and bloom. FFmpeg encodes numbered frames. The included film uses Pixel Perfection Fidelity and our own lighting. It does not establish identical output to the game.

## Closest public projects

| Source | What the project contributes | Decision for Danger Animation |
|---|---|---|
| [BBS 2](https://github.com/mchorse/bbs2) and its [change log](https://github.com/mchorse/bbs-mod-wiki/wiki/Change-log) | Film clips, replay visibility, Hermite pose curves, shake, look-at, path, orbit, IK, eye rigs and time remapping. The 2.6 wiki section describes shutter sampling. | Use the film vocabulary and compare behavior with reference frames. The [Modrinth versions](https://modrinth.com/mod/bbs-mod/versions) checked listed 2.5 releases and a 26.3 beta. A wiki entry alone does not prove a public build. |
| [Mine-imator source](https://github.com/stuffbydavid/Mine-imator), [downloads](https://www.mineimator.com/download), [2.1 preview](https://www.mineimatorforums.com/index.php?/topic/98014-mine-imator-21-pre-release) | 2.0.2 is the listed stable build. The preview describes Java 26.4 worlds, a build tool, .schem and .litematic, custom packs, IK and real-time particle preview. | Useful comparison for import coverage. Its GML-to-C++ and Qt toolchain would add a separate application. No general reuse license was evident in the repository root. |
| [Shorts Studio engine](https://github.com/fahniazz/shorts-studio-skills/tree/main/engines/minecraft) | Closest agent-driven precedent. Separate set, shot plan and direction files, frame checks, Three.js and Remotion, no running game. | Adopt the separation and review sheets. The repo has an MIT license. [Remotion licensing](https://www.remotion.dev/license) is separate. The delivered renderer uses neither dependency. |
| [VoxelFlow Studio](https://github.com/KumarManuSaraswat/voxelflow-studio) | Prompt-driven, editable Blockbench props and export checks. | A useful reference for an agent authoring hats, props and vehicles. Keep changes as reversible scene edits. |
| [MiEx](https://github.com/BramStoutProductions/MiEx) | BSD-3-Clause exporter with USD, chunk payloads, LOD, biome blending, custom packs and replaceable block instances. | Best large-set pipeline reference. For a city, keep distant terrain cheap and animate only nearby doors, chests and vehicles. |
| [MCprep](https://github.com/Moo-Ack-Productions/MCprep) and [ReplayMod](https://github.com/ReplayMod/ReplayMod) | Blender material and effect preparation, and in-game recording from alternate views, respectively. | Useful workflow comparisons. Neither is a runtime requirement. |

The [BBS 2 repository license](https://github.com/mchorse/bbs2/blob/master/LICENSE.md) grants MIT-style permissions with notices. Its [distribution metadata](https://api.modrinth.com/v2/project/bbs-mod) reported all rights reserved. Treat repository code, release bundles, skins, sounds and third-party models as separate permissions. No BBS code or packaged art is embedded in the renderer.

## Latest block data and actual visual coverage

[Mojang's release manifest](https://piston-meta.mojang.com/mc/game/version_manifest_v2.json) and [release article](https://www.minecraft.net/en-us/article/minecraft-java-edition-26-4-1) identified **Java 26.4.1**, released 17 December 2026. The [pinned mcmeta summary](https://github.com/misode/mcmeta/tree/9c21358fc037157af15c05b7dc73484f2e6cfa2b) reports data version 5141 and resource pack 104.0. I checked that every block ID had state metadata and that every default belonged to the declared options. The [26.3 summary](https://github.com/misode/mcmeta/tree/26.3-summary) provides the previous-release comparison.

| Registry | IDs | Added since 26.3 |
|---|---:|---:|
| Blocks | 1,311 | 25 |
| Items | 1,686 | 28 |
| Entity types | 163 | 2 |
| Block entity types | 49 | 0 |
| Particle types | 128 | 1 |
| Sound events | 2,049 | 59 |
| Biomes | 68 | 1 |

There are 5,454 entries across these categories. Multiplying each block's property cardinalities and summing gives **37,840 combinations**. Some represent invisible or technical states. A snow brick stair alone has 80 combinations. New entries include calcite stairs, packed ice bricks and the freezing particle. Entity types include vehicles and projectiles. They do not imply 163 animated rigs.

[Atlas.html](Atlas.html) is an optional offline lookup and file inspector. [index.json](index.json) is the same inventory for agents. Both contain identifiers and state data, without game textures, models or audio. Pin a version per film and only migrate after comparing representative frames. See [Mojang's usage guidelines](https://www.minecraft.net/en-us/usage-guidelines) for distinctions between videos, branding, and distributing game files.

## Import paths

| Input | Evidence and implementation path |
|---|---|
| Skin PNG | [skinview3d](https://github.com/bs-community/skinview3d) is an MIT comparison point for slim arms and layered skins. Danger already samples classic and slim layouts, mirrors legacy limbs, rotates joints, and separates head and clothing layers. Fuxion uses a custom eye-region calibration. Arm choice can be explicit because alpha heuristics can be ambiguous. |
| Blockbench | [Format notes](https://www.blockbench.net/wiki/docs/bbmodel/) document changes in texture paths, UV sizes and keyframe axes. Version 5 changed group structure and fixed old keyframe direction inversions. Preserve UUIDs, parent pivots, scale, UVs, clips and texture references. Compare a rotated limb at three times on either side of the version change. [Blockbench source](https://github.com/JannisX11/blockbench) is GPLv3 with separate plugin provisions. |
| BBS model | [Cubic loader](https://github.com/mchorse/bbs2/blob/master/src/client/java/mchorse/bbs_mod/cubic/model/loaders/CubicModelLoader.java) looks for .bbs.json, PNG and optional OBJ data. The [geometry loader](https://github.com/mchorse/bbs2/blob/master/src/client/java/mchorse/bbs_mod/cubic/model/loaders/GeoCubicModelLoader.java) reads .geo.json and .animation.json. Keep the supplied model folder and associated PNGs together. |
| BBS film | [FilmManager](https://github.com/mchorse/bbs2/blob/master/src/main/java/mchorse/bbs_mod/film/FilmManager.java) uses .dat and [compressed storage](https://github.com/mchorse/bbs2/blob/master/src/main/java/mchorse/bbs_mod/utils/manager/storage/CompressedDataStorage.java). A gzip header alone cannot identify a film. A versioned decoder must resolve external replays, forms, clips and assets. |
| Builds and maps | [Sponge v3](https://github.com/SpongePowered/Schematic-Specification/blob/master/versions/schematic-3.md) defines palette indices, varints and separate block entities. The included importer handles a static subset. [prismarine-schematic](https://github.com/PrismarineJS/prismarine-schematic) reads Sponge v1–3 and old MCEdit. [Litemapy](https://github.com/SmylerMC/litemapy) handles .litematic under GPLv3. [Deepslate](https://github.com/misode/deepslate) is an MIT NBT and resource-pack reference. [Anvil provider](https://github.com/PrismarineJS/prismarine-provider-anvil) advertises through 1.21, so test 26.4.1 before committing. The [current Amulet Core license](https://github.com/Amulet-Team/Amulet-Core/blob/HEAD/LICENSE) states a purchase is required. |
| Vehicles and attachments | Support named sockets such as hand, head, wheel and seat. [glTF](https://github.com/KhronosGroup/glTF) carries node transforms, skinning and animation. The [CC0 Toy Car](https://github.com/KhronosGroup/glTF-Sample-Assets/tree/main/Models/ToyCar) includes eight cameras. It is a useful future interchange test. Wheel rotation should follow distance divided by radius. |
| Speech | [Rhubarb Lip Sync](https://github.com/DanielSWolf/rhubarb-lip-sync) can emit timed mouth cues from audio. Map the JSON to discrete shapes and allow manual changes. The example uses a timed smile overlay and has no audio or automatic lip sync. |

## Particles and matching a reference

The [BBS parser](https://github.com/mchorse/bbs2/blob/31b221f481c0086bf4e41c7a8b74a22c6d66e7cf/src/client/java/mchorse/bbs_mod/particles/ParticleParser.java) registers 24 component names and reads particle_effect, description.basic_render_parameters, curves and components. Its [Molang parser](https://github.com/mchorse/bbs2/blob/master/src/client/java/mchorse/bbs_mod/particles/ParticleMolangParser.java) adds v.get and v.set. The atlas can flag unfamiliar names and references. It does not execute expressions or simulate BBS particles.

Start with a supplied effect folder, its texture sheet and a short reference filmed from a fixed camera. Match spawn counts, local versus world space, lifetimes, flipbook frames, color, blend mode and collision separately. Use a limited expression interpreter with evaluation budgets. [Snowstorm](https://github.com/JannisX11/snowstorm), [Molang](https://github.com/bridge-core/molang) and [three.quarks](https://github.com/Alchemist0823/three.quarks) are references for authoring, expressions and trails.

For vanilla comparison, lock FOV, player pose, light levels, weather, time, texture tick, biome tint, mip levels, pack version and rendering settings. [26.3](https://www.minecraft.net/en-us/article/minecraft-java-edition-26-3) introduced an order-independent transparency option. [26.4](https://www.minecraft.net/en-us/article/minecraft-java-edition-26-4) added improved fog. Both affect screenshots. For a shader look, also lock shader version, exposure, bloom and temporal history. For a BBS film, compare framing, action timing, gaze and secondary motion before adding blur. Frame-check.ipynb checks actual decoded pixels, independently of how the image was created.

## Colab and production

The [Colab FAQ](https://research.google.com/colaboratory/faq.html) describes variable availability, temporary storage, and free-tier restrictions on remote control and distributed workers. Run an interactive notebook on a single CPU runtime. Save output before the runtime is recycled. The notebook was executed locally with its included source. No hosted GPU performance claim is made.

The uploaded monitor and two flipbook effects were tested. A lossless target frame would permit a direct comparison. A good acceptance test checks that the same actor stays registered to a prop during a cut, that repeat renders of a selected frame match, and that missing textures or unsupported components produce a clear report. Large-world streaming, arbitrary shader packs, simulated entities, IK, complete BBS and Blockbench import and an unlimited palette remain future work.
