# Danger Animation 5.0 • Camera and VFX prompt

Copy the section below into a coding agent with the v5.0 checkout.

---

Act as a 3D action director and a rendering engineer. Build an original 9:16 voxel short for Danger Animation 5.0. Use GamerGG19 as the lead and Mira as the second actor. Both skins are in assets/skins/danger. Preserve the skin pixels, layered hair, body proportions and eye positions. Start with scenes/aftershock.json and read V5.md, camera5.py, hdr.py and cfx.py. Build a new scene at scenes/voltage.json. Make all shots reproducible from the scene. Keep the browser editor small. Leave the approved Aftershock film intact.

**Story and staging**

A broken signal at Aftershock Station starts counting down. Mira catches a falling red lens. The hero sees her reflection in the lens, steps into the rain and catches a lightning strike. For one beat the courtyard goes dark. The energy travels through the pavement, lifts the broken signal and turns the countdown into a green departure light. Finish on Mira's relieved reaction. Use a moving hand or bright lens to match the last frame to the opening. Use no titles, HUD, logos or borrowed footage.

**Camera direction**

Use 30 fps and 360 frames. Use contiguous, half-open frame ranges. Compose for 9:16 with a clear foreground, subject and distant background. Keep the important action in the middle 70 percent. Pick one primary camera move per shot. Keep screen direction consistent. Make fast shots readable by holding a clear pose before or after the motion.

| Frames | Direction |
| --- | --- |
| 0–34 | Begin inches above the rain-slick street. Use a low rail past a broken signal, then lock on Mira's hand. |
| 34–64 | First person from GamerGG19 looking at Mira. Hide the viewpoint actor. Let her hand enter the frame before the lens falls. |
| 64–97 | Third-person shoulder behind Mira. Keep the hero sharp beyond her shoulder and rack focus from the red lens to his eyes. |
| 97–134 | Chase the running hero from behind at hip height. Add a slight lag. Preserve his silhouette against the station windows. |
| 134–158 | Match the catch to a truck shot across his hand. Speed up into a short whip and land on a locked close-up. |
| 158–196 | Vertigo dolly with the head held at a constant apparent size. Narrow the light to the eyes. Ease from shock to focus. |
| 196–210 | Hold the pose. Desaturate, pause camera motion, then show exactly two silhouette frames at 208 and 209. |
| 210–255 | Low 125-degree orbit around the torso. Make the energy front travel from the hand into the ground. Slow the action briefly at the top of the lift. |
| 255–292 | Overhead crane reveal showing the ground fracture and a traveling pressure ring. Give the fragments weight and contact shadows. |
| 292–327 | A curved flyby follows the signal rising. End on the green light. |
| 327–360 | Push in on Mira's relief. Match the opening lens position at the last frame. |

Use native camera modes lock, first, third, shoulder, chase, orbit, arc, push, pull, dolly, truck, crane, vertigo, low, overhead, flyby, whip and rail. For rails define exactly four world-space XYZ control points. Use cubic Bezier timing [0.18,0.75,0.28,1] for a fast arrival, [0.65,0,0.34,1] for a strong acceleration and stop, or linear for constant angular velocity. Use timeCurve for action speed within the shot. Avoid a vertical sightline and camera intersections. Place the camera outside solid blocks. Use per-shot focus tracks in world units and short, decaying shake on the impact only. If a shot needs a new feature, implement and test it before using its JSON key.

**Effects and acting**

Use cold slate-blue ambient light, warm window reflections and one scarlet energy source. Protect skin values from clipping. Make the power-up start inside the eyes, follow the actual actor outline, and illuminate close objects. Keep rain visible against the light. Use one branching lightning strike, an expanding shockwave, sparks and two sizes of spinning debris. Make fragments slow under gravity, bounce and settle. Keep an unobstructed face for the emotional beats. Combine named emotions with slight head motion, staggered hand poses, hair follow-through and cloth drag.

Use the aftershock matte with restrained bloom and one brief radial punch. Add only a short RGB split or echo on the fastest cut. Avoid constant glitch, repeated full-screen flashes, flat image warps and decorative overlays. Respect foreground occlusion and motion blur. Finish with one calm shot.

**Engineering deliverables**

1. Deliver a valid new scene and any reusable modules, tests or assets it actually needs. Keep existing scenes compatible. Do not hardcode world coordinates or frame numbers in shared effects.
2. Render a contact sheet at every cut and at peak effect frames. Check clipping, face alignment, horizon, direction, foot planting, prop contact, foreground occlusion and dropped frames. Fix visible mistakes.
3. Test random frame seeks, 30 and 60 fps timing, CPU fallback and strict CUDA on available hardware. Report which were run. Keep the duration at 12 seconds.
4. Export a low-resolution draft, then the final 1080 × 1920 H.264 film. Verify duration and frame count with ffprobe. Keep music optional, local and manually placed. Do not download a soundtrack or perform beat detection.
