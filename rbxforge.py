#!/usr/bin/env python3
"""rbxforge - build Roblox places from a declarative JSON spec. Made for AIs.
JSON in -> .rbxlx out (double-click to open in Roblox Studio). stdlib only.
Commands: schema | init [file] | check spec.json | build spec.json [-o out.rbxlx]
"""
import argparse, base64, json, math, sys

SCHEMA = """\
SPEC (JSON). All numbers are studs/degrees. Unknown keys are errors.
{
 "name": "My Obby",
 "lighting": {"time": 14, "brightness": 2},          // optional; time = 0..24
 "spawn": [0, 1, 0],                                  // required; position of SpawnLocation
 "parts": [ PART, ... ],
 "scripts": [ {"name":"X","type":"Script|LocalScript|ModuleScript",
               "parent":"ServerScriptService|ReplicatedStorage|StarterPlayerScripts|StarterGui|Workspace",
               "source":"luau code"  OR  "file":"path.lua"} ]
}
PART = {
 "name": "unique",            // REQUIRED, unique (after repeat expansion: name1, name2, ...)
 "pos": [x,y,z],              // REQUIRED, center of the part
 "size": [x,y,z],             // default [8,1,8]
 "shape": "Block|Ball|Cylinder|Wedge",   // default Block
 "rot": [rx,ry,rz],           // degrees, default [0,0,0] (prefer one axis)
 "color": "#rrggbb" or red|green|blue|yellow|orange|purple|pink|white|black|gray|brown|cyan|lime
 "material": Plastic|SmoothPlastic|Neon|Wood|WoodPlanks|Grass|Concrete|Metal|Brick|Ice|Glass|Sand|Slate|Granite|Marble|Pebble|Fabric|DiamondPlate|CorrodedMetal|Foil|ForceField
 "transparency": 0..1, "anchored": true, "collide": true,
 "repeat": {"count": 5, "offset": [dx,dy,dz]},   // copies; copy i is moved by offset*i
 "path": true,                // mark as part of the intended route; `check` tests jump gaps in list order
 // --- built-in behaviors (auto-generated runtime Script, no Luau needed) ---
 "kill": true,                // touching kills the player
 "checkpoint": true,          // touching saves respawn point
 "coin": 1,                   // touching gives N Coins (leaderstats) and removes the part
 "goal": true,                // touching gives +1 Wins, resets checkpoint, sends player to spawn
 "bounce": 80,                // touching launches player upward with this speed
 "mover": {"to":[x,y,z], "time": 3},   // ping-pong between pos and `to` (carries players)
 "spinner": {"speed": 90}     // spins around Y in deg/s
}
Player limits for `path` check: horizontal gap <= ~8 studs, rise <= ~6 studs (default jump).
Workflow: init -> edit JSON -> check (fix every ERR/WARN) -> build -> open .rbxlx in Studio.
"""

EXAMPLE = {
    "name": "Obby Demo",
    "lighting": {"time": 14, "brightness": 2},
    "spawn": [0, 2, 0],
    "parts": [
        {"name": "Start", "pos": [0, 0, 0], "size": [24, 1, 24], "color": "green", "material": "Grass", "path": True},
        {"name": "Lava", "pos": [0, -12, 60], "size": [120, 1, 160], "color": "orange", "material": "Neon", "kill": True},
        {"name": "Step", "pos": [0, 0, 18], "size": [8, 1, 8], "color": "blue", "path": True,
         "repeat": {"count": 4, "offset": [0, 1, 10]}},
        {"name": "Ride", "pos": [0, 4, 58], "size": [10, 1, 10], "color": "purple", "path": True,
         "mover": {"to": [0, 4, 74], "time": 3}},
        {"name": "Check", "pos": [0, 4, 90], "size": [12, 1, 12], "color": "yellow", "checkpoint": True, "path": True},
        {"name": "Coin", "pos": [0, 7, 90], "size": [2, 2, 2], "shape": "Ball", "color": "yellow",
         "material": "Neon", "coin": 5, "collide": False, "anchored": True},
        {"name": "Bridge", "pos": [0, 4, 104], "size": [12, 1, 12], "color": "gray", "path": True},
        {"name": "Spin", "pos": [0, 5, 104], "size": [30, 1, 2], "color": "red", "kill": True, "spinner": {"speed": 90}},
        {"name": "Finish", "pos": [0, 4, 118], "size": [14, 1, 14], "color": "lime", "goal": True, "path": True},
    ],
    "scripts": [],
}

MAT = {"Plastic": 256, "SmoothPlastic": 272, "Neon": 288, "Wood": 512, "WoodPlanks": 528, "Marble": 784,
       "Slate": 800, "Concrete": 816, "Granite": 832, "Brick": 848, "Pebble": 864, "CorrodedMetal": 1040,
       "DiamondPlate": 1056, "Foil": 1072, "Metal": 1088, "Grass": 1280, "Sand": 1296, "Fabric": 1312,
       "Ice": 1536, "Glass": 1568, "ForceField": 1584}
COLORS = {"red": "#e53935", "green": "#43a047", "blue": "#1e88e5", "yellow": "#fdd835", "orange": "#fb8c00",
          "purple": "#8e24aa", "pink": "#ec407a", "white": "#f5f5f5", "black": "#212121", "gray": "#9e9e9e",
          "brown": "#6d4c41", "cyan": "#00acc1", "lime": "#76ff03"}
SHAPES = {"Ball": 0, "Block": 1, "Cylinder": 2}
BEHAVIORS = {"kill", "checkpoint", "coin", "goal", "bounce", "mover", "spinner"}
PART_KEYS = {"name", "pos", "size", "shape", "rot", "color", "material", "transparency", "anchored",
             "collide", "repeat", "path"} | BEHAVIORS
TOP_KEYS = {"name", "lighting", "spawn", "parts", "scripts"}
SCRIPT_TYPES = {"Script", "LocalScript", "ModuleScript"}
PARENTS = {"ServerScriptService", "ReplicatedStorage", "StarterPlayerScripts", "StarterGui", "Workspace"}
MAX_GAP, MAX_RISE = 8.0, 6.0


def is_vec(v, n=3):
    return isinstance(v, list) and len(v) == n and all(isinstance(x, (int, float)) and not isinstance(x, bool) for x in v)


def parse_color(c):
    c = COLORS.get(c, c) if isinstance(c, str) else c
    if isinstance(c, str) and len(c) == 7 and c[0] == "#":
        try:
            return int(c[1:], 16)
        except ValueError:
            return None
    return None


def expand(spec):
    out = []
    for p in spec.get("parts", []):
        if not isinstance(p, dict):
            out.append(p)
            continue
        r = p.get("repeat")
        if isinstance(r, dict) and isinstance(r.get("count"), int) and is_vec(r.get("offset")) and is_vec(p.get("pos")):
            for i in range(r["count"]):
                q = {k: v for k, v in p.items() if k != "repeat"}
                q["name"] = f'{p.get("name", "Part")}{i + 1}'
                q["pos"] = [p["pos"][j] + r["offset"][j] * i for j in range(3)]
                out.append(q)
        else:
            out.append(p)
    return out


def check(spec, base_dir="."):
    """Returns (errors, warnings); each is 'path: message | fix'."""
    E, W = [], []
    if not isinstance(spec, dict):
        return ["$: spec must be a JSON object | see `schema`"], W
    for k in spec:
        if k not in TOP_KEYS:
            E.append(f"$.{k}: unknown key | allowed: {sorted(TOP_KEYS)}")
    if not is_vec(spec.get("spawn")):
        E.append("$.spawn: required [x,y,z] | e.g. [0,2,0]")
    lt = spec.get("lighting", {})
    if not isinstance(lt, dict) or set(lt) - {"time", "brightness"}:
        E.append("$.lighting: only {time, brightness} allowed")
    parts = spec.get("parts")
    if not isinstance(parts, list) or not parts:
        E.append("$.parts: required non-empty list")
        parts = []
    for i, p in enumerate(parts):
        w = f"$.parts[{i}]"
        if not isinstance(p, dict):
            E.append(f"{w}: must be an object")
            continue
        for k in p:
            if k not in PART_KEYS:
                E.append(f"{w}.{k}: unknown key | allowed: {sorted(PART_KEYS)}")
        if not isinstance(p.get("name"), str) or not p["name"]:
            E.append(f"{w}.name: required string")
        if not is_vec(p.get("pos")):
            E.append(f"{w}.pos: required [x,y,z]")
        if "size" in p and (not is_vec(p["size"]) or min(p["size"]) <= 0):
            E.append(f"{w}.size: need 3 positive numbers")
        if "rot" in p and not is_vec(p["rot"]):
            E.append(f"{w}.rot: need [rx,ry,rz] degrees")
        if p.get("shape", "Block") not in set(SHAPES) | {"Wedge"}:
            E.append(f"{w}.shape: one of Block|Ball|Cylinder|Wedge")
        if p.get("material", "Plastic") not in MAT:
            E.append(f"{w}.material: unknown | allowed: {sorted(MAT)}")
        if "color" in p and parse_color(p["color"]) is None:
            E.append(f"{w}.color: use '#rrggbb' or {sorted(COLORS)}")
        if "transparency" in p and not (isinstance(p["transparency"], (int, float)) and 0 <= p["transparency"] <= 1):
            E.append(f"{w}.transparency: 0..1")
        for b in ("anchored", "collide", "path", "kill", "checkpoint", "goal"):
            if b in p and not isinstance(p[b], bool):
                E.append(f"{w}.{b}: must be true/false")
        for b in ("coin", "bounce"):
            if b in p and not (isinstance(p[b], (int, float)) and not isinstance(p[b], bool) and p[b] > 0):
                E.append(f"{w}.{b}: positive number")
        if "mover" in p:
            m = p["mover"]
            if not (isinstance(m, dict) and is_vec(m.get("to")) and isinstance(m.get("time"), (int, float)) and m["time"] > 0):
                E.append(f'{w}.mover: need {{"to":[x,y,z],"time":seconds>0}}')
            if p.get("anchored", True) is False:
                E.append(f"{w}.mover: part must be anchored")
        if "spinner" in p and not (isinstance(p["spinner"], dict) and isinstance(p["spinner"].get("speed"), (int, float))):
            E.append(f'{w}.spinner: need {{"speed":deg_per_sec}}')
        if "repeat" in p:
            r = p["repeat"]
            if not (isinstance(r, dict) and isinstance(r.get("count"), int) and 1 <= r["count"] <= 500 and is_vec(r.get("offset"))):
                E.append(f'{w}.repeat: need {{"count":1..500,"offset":[dx,dy,dz]}}')
    if E:
        return E, W
    flat = expand(spec)
    seen = set()
    for q in flat:
        if q["name"] in seen:
            E.append(f'parts: duplicate name "{q["name"]}" | names must be unique (repeat adds 1,2,3 suffix)')
        seen.add(q["name"])
        if q["name"] in ("Terrain", "Camera"):
            E.append(f'parts: name "{q["name"]}" is reserved')
    for i, s in enumerate(spec.get("scripts", [])):
        w = f"$.scripts[{i}]"
        if not isinstance(s, dict) or not s.get("name"):
            E.append(f"{w}: need object with name")
            continue
        if s.get("type", "Script") not in SCRIPT_TYPES:
            E.append(f"{w}.type: one of {sorted(SCRIPT_TYPES)}")
        if s.get("parent", "ServerScriptService") not in PARENTS:
            E.append(f"{w}.parent: one of {sorted(PARENTS)}")
        if ("source" in s) == ("file" in s):
            E.append(f"{w}: give exactly one of source|file")
        src = script_source(s, base_dir, E, w)
        if src is not None:
            if "]]>" in src:
                W.append(f"{w}: contains ']]>' (will be split safely)")
            for bad in ("wait(", "spawn(", "delay("):
                if bad in src.replace("task.wait(", "").replace("task.spawn(", "").replace("task.delay(", ""):
                    W.append(f"{w}: deprecated `{bad}` | use task.{bad}")
    if not E:
        W.extend(playability(flat))
    return E, W


def playability(flat):
    W, route = [], [p for p in flat if p.get("path")]
    for a, b in zip(route, route[1:]):
        sa, sb = a.get("size", [8, 1, 8]), b.get("size", [8, 1, 8])
        gx = max(0, abs(a["pos"][0] - b["pos"][0]) - (sa[0] + sb[0]) / 2)
        gz = max(0, abs(a["pos"][2] - b["pos"][2]) - (sa[2] + sb[2]) / 2)
        gap = math.hypot(gx, gz)
        rise = (b["pos"][1] + sb[1] / 2) - (a["pos"][1] + sa[1] / 2)
        if "mover" in a or "mover" in b:
            continue  # moving parts: gap changes over time, not checked
        if gap > MAX_GAP:
            W.append(f'path {a["name"]}->{b["name"]}: gap {gap:.1f} > {MAX_GAP} studs, likely impossible | move closer or add a part')
        if rise > MAX_RISE:
            W.append(f'path {a["name"]}->{b["name"]}: rise {rise:.1f} > {MAX_RISE} studs, likely impossible | lower the step')
    return W


def script_source(s, base_dir, E, w):
    if "source" in s:
        return s["source"] if isinstance(s["source"], str) else None
    if "file" in s:
        import os
        try:
            with open(os.path.join(base_dir, s["file"]), encoding="utf-8") as f:
                return f.read()
        except OSError as e:
            E.append(f"{w}.file: cannot read ({e.strerror})")
    return None


# ---------------------------------------------------------------- runtime Luau
def lua(v):
    if isinstance(v, bool):
        return "true" if v else "false"
    if isinstance(v, (int, float)):
        return repr(v)
    if isinstance(v, str):
        return json.dumps(v)
    if isinstance(v, list):
        return "{" + ",".join(lua(x) for x in v) + "}"
    return "{" + ",".join(f"[{json.dumps(k)}]={lua(x)}" for k, x in v.items()) + "}"


RUNTIME = r'''-- generated by rbxforge: do not edit, change the JSON spec instead
local Players = game:GetService("Players")
local RunService = game:GetService("RunService")
local DATA = __DATA__
local SPAWN = Vector3.new(unpack(__SPAWN__))
local checkpoint = {}

Players.PlayerAdded:Connect(function(p)
	local ls = Instance.new("Folder"); ls.Name = "leaderstats"; ls.Parent = p
	for _, n in {"Coins", "Wins"} do
		local v = Instance.new("IntValue"); v.Name = n; v.Parent = ls
	end
	p.CharacterAdded:Connect(function(ch)
		local cp = checkpoint[p]
		if cp then task.defer(function() ch:PivotTo(CFrame.new(cp)) end) end
	end)
end)

local function who(hit)
	local ch = hit.Parent
	local p = ch and Players:GetPlayerFromCharacter(ch)
	return p, ch and ch:FindFirstChildOfClass("Humanoid"), ch and ch:FindFirstChild("HumanoidRootPart")
end
local function add(p, n, d) local v = p.leaderstats and p.leaderstats:FindFirstChild(n); if v then v.Value += d end end

local movers, spinners = {}, {}
for name, d in DATA do
	local part = workspace:FindFirstChild(name)
	if not part then warn("rbxforge: missing part " .. name) continue end
	if d.kill then
		part.Touched:Connect(function(hit) local _, h = who(hit); if h then h.Health = 0 end end)
	end
	if d.checkpoint then
		part.Touched:Connect(function(hit)
			local p = who(hit)
			if p then checkpoint[p] = part.Position + Vector3.new(0, part.Size.Y / 2 + 3, 0) end
		end)
	end
	if d.coin then
		local taken = false
		part.Touched:Connect(function(hit)
			local p = who(hit)
			if p and not taken then taken = true; add(p, "Coins", d.coin); part:Destroy() end
		end)
	end
	if d.goal then
		part.Touched:Connect(function(hit)
			local p, _, root = who(hit)
			if p and root then add(p, "Wins", 1); checkpoint[p] = nil; root.CFrame = CFrame.new(SPAWN + Vector3.new(0, 4, 0)) end
		end)
	end
	if d.bounce then
		part.Touched:Connect(function(hit)
			local _, _, root = who(hit)
			if root then local v = root.AssemblyLinearVelocity; root.AssemblyLinearVelocity = Vector3.new(v.X, d.bounce, v.Z) end
		end)
	end
	if d.mover then table.insert(movers, {part = part, a = part.Position, b = Vector3.new(unpack(d.mover.to)), t = d.mover.time}) end
	if d.spinner then table.insert(spinners, {part = part, s = math.rad(d.spinner.speed)}) end
end

local clock = 0
RunService.Heartbeat:Connect(function(dt)
	clock += dt
	for _, m in movers do
		local old = m.part.Position
		local alpha = (1 - math.cos(clock * math.pi / m.t)) / 2
		local new = m.a:Lerp(m.b, alpha)
		local delta, sz = new - old, m.part.Size
		for _, p in Players:GetPlayers() do
			local root = p.Character and p.Character:FindFirstChild("HumanoidRootPart")
			if root then
				local r = root.Position - old
				if math.abs(r.X) <= sz.X / 2 + 1 and math.abs(r.Z) <= sz.Z / 2 + 1 and r.Y > 0 and r.Y <= sz.Y / 2 + 5 then
					root.CFrame += delta
				end
			end
		end
		m.part.CFrame = m.part.CFrame.Rotation + new
	end
	for _, s in spinners do s.part.CFrame *= CFrame.Angles(0, s.s * dt, 0) end
end)
'''


# ---------------------------------------------------------------- rbxlx writer
class W:
    def __init__(self):
        self.n = 0
        self.o = []

    def open(self, cls, props):
        self.n += 1
        self.o.append(f'<Item class="{cls}" referent="RBX{self.n}"><Properties>{"".join(props)}</Properties>')

    def close(self):
        self.o.append("</Item>")


def s_(n, v): return f'<string name="{n}">{esc(v)}</string>'
def b_(n, v): return f'<bool name="{n}">{"true" if v else "false"}</bool>'
def f_(n, v): return f'<float name="{n}">{v}</float>'
def t_(n, v): return f'<token name="{n}">{v}</token>'
def v3(n, v): return f'<Vector3 name="{n}"><X>{v[0]}</X><Y>{v[1]}</Y><Z>{v[2]}</Z></Vector3>'
def code(n, v): return f'<ProtectedString name="{n}"><![CDATA[{v.replace("]]>", "]]]]><![CDATA[>")}]]></ProtectedString>'


def esc(v):
    return str(v).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def rotmat(r):
    a, b, c = (math.radians(x) for x in r)
    ca, sa, cb, sb, cc, sc = math.cos(a), math.sin(a), math.cos(b), math.sin(b), math.cos(c), math.sin(c)
    X = [[1, 0, 0], [0, ca, -sa], [0, sa, ca]]
    Y = [[cb, 0, sb], [0, 1, 0], [-sb, 0, cb]]
    Z = [[cc, -sc, 0], [sc, cc, 0], [0, 0, 1]]
    mm = lambda A, B: [[sum(A[i][k] * B[k][j] for k in range(3)) for j in range(3)] for i in range(3)]
    return mm(mm(X, Y), Z)


def cframe(pos, rot):
    m = rotmat(rot)
    tags = "".join(f"<R{i}{j}>{round(m[i][j], 6)}</R{i}{j}>" for i in range(3) for j in range(3))
    return f'<CoordinateFrame name="CFrame"><X>{pos[0]}</X><Y>{pos[1]}</Y><Z>{pos[2]}</Z>{tags}</CoordinateFrame>'


def part_props(p, spawn=False):
    col = parse_color(p.get("color", "gray")) or 0x9E9E9E
    props = [s_("Name", p["name"]), cframe(p["pos"], p.get("rot", [0, 0, 0])), v3("size", p.get("size", [8, 1, 8])),
             f'<Color3uint8 name="Color3uint8">{0xFF000000 | col}</Color3uint8>',
             t_("Material", MAT[p.get("material", "Plastic")]), b_("Anchored", p.get("anchored", True)),
             b_("CanCollide", p.get("collide", True)), f_("Transparency", p.get("transparency", 0))]
    if p.get("shape", "Block") in SHAPES and not spawn:
        props.append(t_("shape", SHAPES[p.get("shape", "Block")]))
    return props


def build(spec, base_dir="."):
    w = W()
    flat = expand(spec)
    beh = {q["name"]: {k: q[k] for k in BEHAVIORS if k in q} for q in flat if BEHAVIORS & set(q)}
    lt = spec.get("lighting", {})
    w.open("Workspace", [s_("Name", "Workspace")])
    sp = spec["spawn"]
    w.open("SpawnLocation", part_props({"name": "SpawnLocation", "pos": sp, "size": [6, 1, 6], "color": "white"}, True)
           + [b_("Neutral", True), '<int name="Duration">0</int>'])
    w.close()
    for q in flat:
        cls = "WedgePart" if q.get("shape") == "Wedge" else "Part"
        w.open(cls, part_props(q))
        w.close()
    for s in spec.get("scripts", []):
        if s.get("parent") == "Workspace":
            emit_script(w, s, base_dir)
    w.close()
    lp = [s_("Name", "Lighting")]
    if "time" in lt:
        lp.append(f_("ClockTime", lt["time"]))
    if "brightness" in lt:
        lp.append(f_("Brightness", lt["brightness"]))
    w.open("Lighting", lp)
    w.close()
    w.open("ReplicatedStorage", [s_("Name", "ReplicatedStorage")])
    for s in spec.get("scripts", []):
        if s.get("parent") == "ReplicatedStorage":
            emit_script(w, s, base_dir)
    w.close()
    w.open("ServerScriptService", [s_("Name", "ServerScriptService")])
    if beh:
        rt = RUNTIME.replace("__DATA__", lua(beh)).replace("__SPAWN__", lua([sp[0], sp[1], sp[2]]))
        w.open("Script", [s_("Name", "RbxforgeRuntime"), code("Source", rt)])
        w.close()
    for s in spec.get("scripts", []):
        if s.get("parent", "ServerScriptService") == "ServerScriptService":
            emit_script(w, s, base_dir)
    w.close()
    w.open("StarterGui", [s_("Name", "StarterGui")])
    for s in spec.get("scripts", []):
        if s.get("parent") == "StarterGui":
            emit_script(w, s, base_dir)
    w.close()
    w.open("StarterPlayer", [s_("Name", "StarterPlayer")])
    w.open("StarterPlayerScripts", [s_("Name", "StarterPlayerScripts")])
    for s in spec.get("scripts", []):
        if s.get("parent") == "StarterPlayerScripts":
            emit_script(w, s, base_dir)
    w.close()
    w.close()
    return '<roblox version="4">' + "".join(w.o) + "</roblox>"


def emit_script(w, s, base_dir):
    E = []
    src = script_source(s, base_dir, E, "script") or ""
    w.open(s.get("type", "Script"), [s_("Name", s["name"]), code("Source", src)])
    w.close()


def main(argv=None):
    ap = argparse.ArgumentParser(prog="rbxforge", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("schema")
    i = sub.add_parser("init"); i.add_argument("file", nargs="?", default="game.json")
    c = sub.add_parser("check"); c.add_argument("spec")
    b = sub.add_parser("build"); b.add_argument("spec"); b.add_argument("-o", "--out")
    a = ap.parse_args(argv)
    if a.cmd == "schema":
        print(SCHEMA)
        return 0
    if a.cmd == "init":
        with open(a.file, "w", encoding="utf-8") as f:
            json.dump(EXAMPLE, f, indent=1)
        print(f"wrote {a.file}")
        return 0
    import os
    try:
        with open(a.spec, encoding="utf-8") as f:
            spec = json.load(f)
    except (OSError, json.JSONDecodeError) as e:
        print(f"ERR {a.spec}: {e}")
        return 1
    base = os.path.dirname(os.path.abspath(a.spec))
    E, Wn = check(spec, base)
    for m in E:
        print("ERR ", m)
    for m in Wn:
        print("WARN", m)
    if E:
        return 1
    if a.cmd == "check":
        print(f"OK {len(expand(spec))} parts, {len(spec.get('scripts', []))} scripts, {len(Wn)} warnings")
        return 0
    out = a.out or os.path.splitext(a.spec)[0] + ".rbxlx"
    with open(out, "w", encoding="utf-8") as f:
        f.write(build(spec, base))
    print(f"OK built {out} ({len(expand(spec))} parts, {len(Wn)} warnings). Open in Roblox Studio.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
