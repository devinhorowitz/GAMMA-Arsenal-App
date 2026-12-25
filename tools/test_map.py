"""Run arsenal_map.script, with the real arsenal_tracking.script behind it, under LuaJIT against
stubs (the PDA map's spots, the smart terrains) and check the markers of the tracked guns' last
sightings: one on the camp of each gun's latest sighting that names one; guns seen at one camp
share it; none for a hint, a camp the game does not have, a gun no longer tracked, with MCM's
detail at Hints or its switch off; the hint names the gun and says what its page says, now; a
marker moves with a newer sighting, comes back where another mod took it off, and one that has not
changed is left alone; none is ever added saved; and a failure is caught and logged once.

    python test_map.py            the real script
    python test_map.py MUTANT     a broken copy (see MUTANTS); the run must fail
"""
import io
import os
import sys

from lua_jit import L

HERE = os.path.dirname(os.path.abspath(__file__))
GD = os.path.join(HERE, "..", "gamedata", "scripts")
SRC = io.open(os.path.join(GD, "arsenal_map.script"), encoding="latin-1").read()
TRACKING = io.open(os.path.join(GD, "arsenal_tracking.script"), encoding="latin-1").read()

STUBS = r"""
local T = { st_arsenal_spot_now = "Just now", st_arsenal_spot_hour = "An hour ago", st_arsenal_spot_hours = "%s hours ago",
    st_arsenal_spot_day = "A day ago", st_arsenal_spot_days = "%s days ago", st_arsenal_spot_line = "%s: %s, %s",
    st_arsenal_spot_to = "%s; headed for %s", st_gar_camp_name = "Garbage. Depot", st_agr_camp_name = "Agroprom. Institute" }
HOUR = 12
game = { translate_string = function(k) return T[k] or k end,
    get_game_time = function() return { get = function() return 2012, 6, 10, HOUR, 0 end } end }
arsenal_where = { who_text = function(how) return how.who or ("a " .. how.faction) end,
    place_text = function(place, lvl) return lvl or "" end }
MODELS = {}
for _, m in ipairs({ { "wpn_ak74", "AK-74" }, { "wpn_pm", "PM" }, { "wpn_vss", "VSS" } }) do
    MODELS[m[1]] = { sec = m[1], name = m[2], cat = "rifles", variants = {} }
end
arsenal_data = { FACTIONS = {}, get = function(k) return MODELS[k] end }
arsenal_intel = { listed = function() return true end }
PREC, MARKS = 2, true
arsenal_mcm = { spotted = function() return PREC end, map_marks = function() return MARKS end }
SIMBOARD = { smarts_by_names = { gar_camp = { id = 500 }, agr_camp = { id = 501 } } }
PRINTED = {}
function printf(fmt, ...) PRINTED[#PRINTED + 1] = string.format(fmt, ...) end
-- the map: a spot is an object's id and a type; what was done to it, in order
SPOTS, LOG = {}, {}
local function key(id, spot) return spot .. "@" .. id end
level = {
    map_has_object_spot = function(id, spot) return SPOTS[key(id, spot)] and 1 or 0 end,
    map_add_object_spot = function(id, spot, hint)
        if BROKEN then error("no map") end
        LOG[#LOG + 1] = "add " .. key(id, spot); SPOTS[key(id, spot)] = hint
    end,
    map_add_object_spot_ser = function(id, spot, hint) LOG[#LOG + 1] = "SAVED"; SPOTS[key(id, spot)] = hint end,
    map_change_spot_hint = function(id, spot, hint) LOG[#LOG + 1] = "hint " .. key(id, spot); SPOTS[key(id, spot)] = hint end,
    map_remove_object_spot = function(id, spot) LOG[#LOG + 1] = "remove " .. key(id, spot); SPOTS[key(id, spot)] = nil end,
}
"""

MUTANTS = {
    "vague_marked": ("not s.vague and s.smart and", "s.smart and"),
    "newest_only": ("        if se then return se, s end\n", "        return se, s\n"),
    "unknown_camp": ("        if se then return se, s end\n", "        if s.smart then return se, s end\n"),
    "hints_marked": (" or arsenal_tracking.precision() == arsenal_tracking.HINTS then", " then"),
    "switch_ignored": ("if not (arsenal_tracking and arsenal_mcm.map_marks())", "if not arsenal_tracking"),
    "one_per_camp": ('out[se.id] and (out[se.id] .. "\\\\n \\\\n" .. text) or text', "text"),
    "line_break": ('e.name .. "\\\\n" ..', 'e.name .. "\\n" ..'),
    "never_off": ("            if on_map(id) then level.map_remove_object_spot(id, SPOT) end\n", ""),
    "off_twice": ("if on_map(id) then level.map_remove_object_spot(id, SPOT) end", "level.map_remove_object_spot(id, SPOT)"),
    "add_every_time": ("        if not on_map(id) then\n", "        if true then\n"),
    "lost_stays_lost": ("        if not on_map(id) then\n", "        if not placed[id] then\n"),
    "hint_stale": ("            level.map_change_spot_hint(id, SPOT, hint)\n", ""),
    "hint_every_time": ("        elseif placed[id] ~= hint then", "        else"),
    "saved": ("level.map_add_object_spot(", "level.map_add_object_spot_ser("),
    "unguarded": ("    local ok, err = pcall(update)", "    local ok, err = true, update()"),
    "log_every_time": ("    if not ok and not said[tostring(err)] then", "    if not ok then"),
    "silent": ('        printf("[arsenal] the map', '        local _ = ("[arsenal] the map'),
}


def main():
    src = SRC
    if len(sys.argv) > 1:
        old, new = MUTANTS[sys.argv[1]]
        assert src.count(old) == 1, old
        src = src.replace(old, new)
    lua = L.LuaRuntime(unpack_returned_tuples=True)
    lua.execute(STUBS)
    load = lua.eval("function(name, src) local env = setmetatable({}, {__index = _G}); local f = assert(loadstring(src)); "
                    "setfenv(f, env); _G[name] = env; f(); return env end")
    trk = load("arsenal_tracking", TRACKING)
    m = load("arsenal_map", src)
    g = lua.globals()
    fails = []

    def check(cond, what):
        print(("ok    " if cond else "FAIL  ") + what)
        if not cond:
            fails.append(what)

    def go():
        """what the PDA opening does: the spots after it, and what was done to them"""
        lua.execute("LOG = {}")
        try:
            m.refresh()
        except L.LuaError as e:
            return {"error": str(e).splitlines()[0]}, []
        return dict(g.SPOTS.items()), list(g.LOG.values())

    def seen(sec, *spots):
        """a tracked gun's sightings, newest first: (who, camp, level, vague, hour)"""
        lua.eval("function(st, sec) st.tracked[sec] = true end")(trk.state(), sec)
        trk.state().spots[sec] = lua.table_from([lua.table_from(
            {"name": w, "faction": "dolg", "smart": c, "lvl": lv, "vague": v or None,
             "when": lua.table_from({"y": 2012, "mo": 6, "d": 10, "h": h, "mi": 0})}) for w, c, lv, v, h in spots])

    GAR, AGR = "arsenal_spotted@500", "arsenal_spotted@501"
    check(go() == ({}, []), "nothing tracked, no marker")
    seen("wpn_ak74", ("Ivan", "gar_camp", "l02", False, 10), ("Petro", "agr_camp", "l03", False, 9))
    seen("wpn_pm")
    got, log = go()
    check(got == {GAR: "AK-74\\n2 hours ago: Ivan, Garbage. Depot"} and log == ["add " + GAR],
          "the camp of its latest sighting, not of the one before; none for a gun nobody was seen with: %s %s" % (got, log))
    check(go()[1] == [], "the PDA opened again with nothing new: the marker is left alone")
    g.HOUR = 13
    got, log = go()
    check(got == {GAR: "AK-74\\n3 hours ago: Ivan, Garbage. Depot"} and log == ["hint " + GAR],
          "an hour later its hint says so: %s %s" % (got, log))
    seen("wpn_pm", ("Fred", "gar_camp", "l02", False, 13))
    got, _ = go()
    check(got == {GAR: "AK-74\\n3 hours ago: Ivan, Garbage. Depot\\n \\nPM\\nJust now: Fred, Garbage. Depot"},
          "another gun seen at the same camp shares its marker, by name: %s" % got)
    seen("wpn_ak74", ("Vasya", "agr_camp", "l03", False, 13), ("Ivan", "gar_camp", "l02", False, 10))
    got, log = go()
    check(got == {GAR: "PM\\nJust now: Fred, Garbage. Depot", AGR: "AK-74\\nJust now: Vasya, Agroprom. Institute"},
          "seen elsewhere, its marker is there now: %s" % got)
    seen("wpn_pm", ("Rookie", "agr_camp", "l03", True, 13), ("Lost", None, "l03", False, 12),
         ("Gone", "no_such_camp", "l03", False, 12), ("Fred", "gar_camp", "l02", False, 11))
    got, _ = go()
    check(got.get(GAR) == "PM\\n2 hours ago: Fred, Garbage. Depot" and "PM" not in got.get(AGR, ""),
          "a hint, a sighting with no camp and one at a camp the game lacks: the latest that names one keeps the marker: %s" % got)
    lua.execute('SPOTS["%s"] = nil' % GAR)
    got, log = go()
    check(GAR in got and log == ["add " + GAR], "one taken off by another mod comes back: %s" % log)
    lua.execute('SPOTS["%s"] = nil' % GAR)
    trk.set_tracked(g.MODELS["wpn_pm"], False)
    got, log = go()
    check(list(got) == [AGR] and log == [], "a gun no longer tracked has none, and none is taken off twice: %s %s" % (got, log))
    g.PREC = 1
    got, log = go()
    check(got == {} and log == ["remove " + AGR], "with the detail at Hints there are none: %s %s" % (got, log))
    check(go()[1] == [], "and nothing more to do after")
    g.PREC = 2
    got = go()[0]
    g.MARKS = False
    off, log = go()
    check(list(got) == [AGR] and off == {}, "back with Standard; none with MCM's switch off: %s %s" % (got, off))
    g.MARKS = True
    g.BROKEN = True
    n = len(g.PRINTED)
    got = [go()[0] for _ in range(2)]
    check(got == [{}, {}] and len(g.PRINTED) == n + 1 and "no map" in g.PRINTED[n + 1],
          "a map that fails: caught, logged once: %s %s" % (got, list(g.PRINTED.values())))
    g.BROKEN = None
    check(list(go()[0]) == [AGR], "and the marker comes when it works again")

    print("%d failed" % len(fails))
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
