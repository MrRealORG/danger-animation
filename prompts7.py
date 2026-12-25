"""Offline phrase matcher: short English or Roman Urdu -> .d7. It is a small fixed vocabulary, not a language model.
For anything richer, give AI-DIRECTOR.md to an AI and let it write the .d7 lines."""
import re
EMO = {"laugh": r"laugh|hans|hass|haste", "chuckle": r"chuckle|halka hans", "shock": r"shock|surpris|hairan|chaunk", "rage": r"angry|rage|gussa|ghussa", "smirk": r"smirk|muskur|smile", "fear": r"scared|fear|afraid|dar\b|dara", "relief": r"relief|sukoon|rahat", "suspicion": r"suspicio|shak"}
CAM = {"orbit": r"orbit|around|circle|ghoom|ghuma|gird", "push": r"push in|closer|zoom in|qareeb|paas", "pull": r"pull back|zoom out|door|peeche", "dollyzoom": r"dolly zoom|vertigo"}
WHO = {"GamerGG19": r"gamergg19|gamer", "Mira": r"mira", "Lexion": r"lexion", "MaizG": r"maizg", "AaizG": r"aaizg", "BaizG": r"baizg"}
def to_d7(text):
    t = text.lower(); who = next((k for k, r in WHO.items() if re.search(r, t)), "GamerGG19"); m = re.search(r"([\d.]+)\s*(?:s\b|sec|second)", t); n = round(float(m[1]) * 30) if m else 90
    cam = next((k for k, r in CAM.items() if re.search(r, t)), "static"); emo = [k for k, r in EMO.items() if re.search(r, t)]; emo = [e for e in emo if not (e == "laugh" and "chuckle" in emo)] or ["calm"]
    L = [f"# {text}", f'film title="{who}" fps=30 frames={n} size=1080x1080 dimension=void', "look ambient=(.11,.10,.105) keyColor=(.40,.36,.32) rimColor=(.6,.7,.95) rimDir=(.7,.35,-.6) horizon=(.08,.1,.15) zenith=(.03,.04,.07) nadir=(.03,.03,.05) fog=(.06,.08,.12)", "block smooth_stone at=(-7,-1,-7) to=(6,-1,6)", "light at=(-2,3.4,2.6) color=(1,.86,.7) power=5 radius=11", f"actor {who} skin={dict(MaizG='MaizG-2').get(who, who)} at=(0,0,0) yaw=0 face=pixel blink=.8", f"0..{n} {who} clip idle"]
    L.append({"orbit": f"0..{n} camera orbit {who}.head angle=-40..40 radius=2.6 height=.1 fov=42 lock=eyes anchor=(.5,.42) ease=smooth", "push": f"0..{n} camera push {who}.head radius=4.2..1.7 fov=42 lock=eyes anchor=(.5,.42) ease=smooth", "pull": f"0..{n} camera pull {who}.head radius=1.7..4.2 fov=42 lock=eyes anchor=(.5,.42) ease=smooth", "dollyzoom": f"0..{n} camera dollyzoom {who}.head fov=24..64 radius=4.4 angle=12 ease=smooth", "static": f"0..{n} camera static {who}.head eye=(.3,1.7,2.4) fov=38 lock=eyes anchor=(.5,.42)"}[cam])
    a, z = round(n * .15), round(n * .92); w = (z - a) / len(emo); L += [f"{round(a + i * w)}..{round(a + (i + 1) * w)} {who}.face {e} strength=.8" for i, e in enumerate(emo)]
    if re.search(r"bara|big|grow|giant|barh", t): L.append(f"{a}..{z} {who}.scale keys=[{a}:100%,{(a + z) // 2}:135%,{z}:100%] pivot=feet")
    if re.search(r"can\b|soda|drink|cola|pee|peeta", t): L += ["object can kind=can at=(-.27,1.06,.38) pivot=grip", f"0..{n} lock {who}.handR to=can.grip blend=0", f"{a}..{z} can.scale keys=[{a}:100%,{(a + z) // 2}:125%,{z}:100%] pivot=grip"]
    return "\n".join(L) + "\n"
