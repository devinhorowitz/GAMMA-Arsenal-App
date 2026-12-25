"""Run arsenal_tracking.script under LuaJIT against stubs (the Zone's server objects, the game
graph, the clock, the catalog) and check "last spotted": which guns can be tracked and how many;
who carries a tracked gun now (living fighters of a squad, a faction's, each once; not a body,
the actor, a squadless fighter or a gun on the ground), with the camp his squad is at and where
it is headed; which carrier a PDA, a talk or a network search knows of (its level, else its
faction; anyone for a search); the sightings kept (newest first, KEEP of them) and told on the
PDA; the rumor's words; what a sighting says at each precision, a low-ranked witness's only a
hint; its age and when it goes stale; the searches earned (ENTRIES models, TAGS identifications,
each fighter once, a mechanic's upgrade tier given for a tool kit, each tier once) and spent
(kept when nobody carries one); and the save, which keeps only the living fighters identified.

    python test_tracking.py            the real script
    python test_tracking.py MUTANT     a broken copy (see MUTANTS); the run must fail
"""
import io
import os
import sys

from lua_jit import L

HERE = os.path.dirname(os.path.abspath(__file__))
SRC = io.open(os.path.join(HERE, "..", "gamedata", "scripts", "arsenal_tracking.script"), encoding="latin-1").read()

STUBS = r"""
local T = { st_arsenal_in = "in %s", l01_escape = "Cordon", l02_garbage = "Garbage", l03_agroprom = "Agroprom",
    st_faction_dolg = "Duty", st_faction_stalker = "Loner", st_faction_bandit = "Bandit", st_faction_freedom = "Freedom",
    st_arsenal_spot_now = "Just now", st_arsenal_spot_hour = "An hour ago", st_arsenal_spot_hours = "%s hours ago",
    st_arsenal_spot_day = "A day ago", st_arsenal_spot_days = "%s days ago",
    st_arsenal_spot_line = "%s: %s, %s", st_arsenal_spot_to = "%s; headed for %s",
    st_arsenal_spot_where_now = "%s. Now: %s", st_arsenal_spot_gone = "%s. No longer about",
    st_arsenal_spot_news = "Last spotted, %s. %s",
    st_arsenal_rumor_spot = "Saw %s with the %s you're after: %s.",
    st_arsenal_rumor_spot_to = "%s His squad was headed for %s.",
    st_arsenal_rumor_spot_vague = "Heard %s has the %s you're after, %s.",
    st_arsenal_search_earned = "A network search earned (%s in hand)",
    st_arsenal_search_earned_kit = "For the kit: a network search earned (%s in hand)",
    st_gar_smart_terrain_3_5_name = "Garbage. Train Depot", st_agr_smart_terrain_1_6_name = "Agroprom. Institute" }
NOW = { 2012, 6, 10, 12, 0 }
game = { translate_string = function(k) return T[k] or k end,
    get_game_time = function() return { get = function() return NOW[1], NOW[2], NOW[3], NOW[4], NOW[5] end } end }
-- arsenal_where's two helpers, as they phrase things
arsenal_where = {
    who_text = function(how)
        local f = T["st_faction_" .. tostring(how.faction)] or tostring(how.faction)
        if how.who then return f .. " fighter " .. how.who end
        return "a " .. f .. " fighter"
    end,
    place_text = function(place, lvl)
        if place then return "near vertex " .. tostring(place.gv) end
        return lvl and ("in " .. (T[lvl] or lvl)) or ""
    end,
}
MODELS = {}
local function gun(sec, name, cat, members)
    MODELS[sec] = { sec = sec, name = name, cat = cat, variants = { { sec = sec, members = members or { sec } } } }
end
gun("wpn_ak74", "AK-74", "rifles")
-- a gun with a scope on is a section of its own that the catalog leaves out: it names its gun
PARENTS = { wpn_ak74_1p29 = "wpn_ak74", wpn_ak74 = "wpn_ak74", wpn_other_1p29 = "wpn_other" }
ini_sys = { r_string_ex = function(self, sec, key) return key == "parent_section" and PARENTS[sec] or nil end }
gun("wpn_pm", "PM", "pistols")
gun("wpn_toz34", "TOZ-34", "shotguns")
gun("wpn_vintorez", "VSS", "snipers")
gun("wpn_rpg7", "RPG-7", "launchers")
gun("wpn_knife", "Knife", "melee")
gun("ammo_9x19_fmj", "9x19", "ammo")
arsenal_data = { FACTIONS = { "stalker", "dolg", "bandit", "freedom" }, get = function(k) return MODELS[k] end,
    entry_for = function(k) return MOVED and MODELS[MOVED[k]] end }
LISTED = {}
arsenal_intel = { listed = function(e) return LISTED[e.sec] ~= false end }
NEWS = {}
PREC = 2
arsenal_mcm = { tell = function(s) NEWS[#NEWS + 1] = s; return true end, spotted = function() return PREC end }
CB = {}
function RegisterScriptCallback(name, fn) CB[name] = fn end
PRINTED = {}
function printf(fmt, ...) PRINTED[#PRINTED + 1] = string.format(fmt, ...) end

-- the Zone
clsid = { smart_terrain = 77 }
STALKER = 1
function IsStalker(o, c) return c == STALKER end
ranks = { get_se_obj_rank_name = function(p) return p.rank_name end }
LEVEL_OF = { [100] = 2, [200] = 3, [300] = 1 }
LEVELS = { "l01_escape", "l02_garbage", "l03_agroprom" }
function game_graph() return { vertex = function(self, gv)
    local l = LEVEL_OF[gv]
    if not l then error("no vertex " .. tostring(gv)) end
    return { level_id = function() return l end }
end } end
OBJS = {}
PASSES = 0
SIM = { level_name = function(self, id) return LEVELS[id] end,
    iterate_objects = function(self, fn) PASSES = PASSES + 1; for _, o in pairs(OBJS) do fn(o) end end }
function alife() return SIM end
function alife_object(id) return id and OBJS[id] or nil end
function item(id, sec, parent)
    OBJS[id] = { id = id, parent_id = parent, section_name = function() return sec end, clsid = function() return 5 end }
end
function npc(id, name, comm, rank, gv, group, dead)
    OBJS[id] = { id = id, group_id = group, m_game_vertex_id = gv, position = { x = 1.04, y = 2, z = 3 }, rank_name = rank,
        section_name = function() return "stalker" end, clsid = function() return STALKER end,
        alive = function() return not dead end, character_name = function() return name end,
        community = function() return comm end }
end
function squad(id, at, to)
    OBJS[id] = { id = id, smart_id = at, assigned_target_id = to, section_name = function() return "squad" end,
        clsid = function() return 9 end }
end
function smart(id, name)
    OBJS[id] = { id = id, name = function() return name end, clsid = function() return 77 end,
        section_name = function() return "smart_terrain" end }
end
function world()
    OBJS = {}
    smart(500, "gar_smart_terrain_3_5"); smart(501, "agr_smart_terrain_1_6"); smart(502, "esc_smart_unnamed")
    squad(600, 500, 501); squad(601, 501, 501); squad(602, 502, nil)
    npc(10, "Ivan Petrenko", "dolg", "experienced", 100, 600)
    npc(11, "Vasya", "bandit", "novice", 200, 601)
    npc(12, "Dead Man", "dolg", "veteran", 100, 600, true)
    npc(13, "Loner Alone", "stalker", "veteran", 100, 65535)
    npc(14, "Zombie", "zombied", "veteran", 100, 600)
    npc(15, "Fred", "freedom", "veteran", 300, 602)
    -- the player, as a fighter of a squad would look (id 0): never a carrier
    npc(0, "Player", "dolg", "veteran", 100, 600)
    item(20, "wpn_ak74_1p29", 10)
    item(21, "wpn_ak74", 11); item(22, "wpn_ak74", 11)
    item(23, "wpn_ak74", 12); item(24, "wpn_ak74", 13); item(25, "wpn_ak74", 0); item(26, "wpn_ak74", 14)
    item(27, "wpn_pm", 15)
    item(28, "wpn_ak74", 65535)
    item(30, "wpn_other_1p29", 15)
    -- one object whose engine call fails: the pass goes on
    OBJS[29] = { id = 29, parent_id = 10, section_name = function() error("bad object") end }
end
world()
"""

MUTANTS = {
    "list_unlisted": ("        if trackable(e) then out[#out + 1] = e end", "        out[#out + 1] = e"),
    "list_unsorted": ("        if a.name ~= b.name then return a.name < b.name end\n", "        if a.name ~= b.name then return a.name > b.name end\n"),
    "scoped_missed": ('        k = want[ini_sys:r_string_ex(sec, "parent_section") or ""] or false', "        k = false"),
    "count_orphans": ("        if trackable(arsenal_data.get(k)) then n = n + 1 end", "        n = n + 1"),
    "regroup_never": ('    RegisterScriptCallback("actor_on_first_update", actor_on_first_update)\n', ""),
    "regroup_drops": ("        local nk = e and e.sec or k\n", "        local nk = e and e.sec or \"\"\n"),
    "regroup_spots": ("        spots[nk] = spots[nk] or st.spots[k]\n", ""),
    "max": ('    if count() >= MAX then return false, "full" end\n', ""),
    "untrack_keeps_spots": ("        st.tracked[e.sec], st.spots[e.sec] = nil, nil", "        st.tracked[e.sec] = nil"),
    "trackable_any": ("    return e ~= nil and GUNS[e.cat] == true and arsenal_intel",
                      "    return e ~= nil and arsenal_intel"),
    "trackable_unlisted": (" and arsenal_intel ~= nil and arsenal_intel.listed(e) == true\n", "\n"),
    "dead_carrier": ("IsStalker(nil, p:clsid()) and p:alive() and p.group_id ~= NOBODY", "IsStalker(nil, p:clsid()) and p.group_id ~= NOBODY"),
    "squadless": ("p:alive() and p.group_id ~= NOBODY and is_faction", "p:alive() and is_faction"),
    "actor": ("pid == NOBODY or pid == 0 then return end", "pid == NOBODY then return end"),
    "twice": (' or seen[k .. ":" .. pid] then return end', " then return end"),
    "non_faction": (" and is_faction(p:community())) then", ") then"),
    "arrived_heading": ("        to = to ~= at and to or nil })", "        to = to })"),
    "pick_any_level": ("        if src.any or (src.lvl and c.lvl == src.lvl) then", "        if true then"),
    "pick_no_faction": ("        elseif src.faction and c.faction == src.faction then", "        elseif false then"),
    "pick_kin_first": ("    local from = #near > 0 and near or kin", "    local from = #kin > 0 and kin or near"),
    "keep_all": ("    while #list > KEEP do table.remove(list) end\n", ""),
    "oldest_first": ("    table.insert(list, 1, s)", "    table.insert(list, s)"),
    "no_news": ('        arsenal_mcm.tell(string.format(T("st_arsenal_spot_news"), name_of(k), line(s)))', "        local _ = 0"),
    "vague_ignored": ("    local p = s.vague and HINTS or precision()", "    local p = precision()"),
    "hints_named": ("        return arsenal_where.who_text({ faction = s.faction }), arsenal_where.place_text(nil, s.lvl), nil, p",
                    "        return arsenal_where.who_text({ who = s.name, faction = s.faction }), arsenal_where.place_text(nil, s.lvl), nil, p"),
    "precise_ignored": ("    if p == PRECISE then", "    if false then"),
    "gone_ignored": (" and p:alive() and p:character_name() == s.name) then return nil end", " and p:alive()) then return nil end"),
    "search_free": ("    st.searches = st.searches - 1\n    return record", "    return record"),
    "search_nobody_spends": ('    if not c then return nil, "nobody" end\n    st.searches = st.searches - 1',
                             '    st.searches = st.searches - 1\n    if not c then return nil, "nobody" end'),
    "entries_threshold": ("    if st.entries >= ENTRIES then", "    if st.entries > ENTRIES then"),
    "tags_threshold": ("    if st.tags >= TAGS then", "    if st.tags > TAGS then"),
    "tag_every_time": ("    if not (id and name) or st.tagged[id] == name then return false end",
                       "    if not (id and name) then return false end"),
    "tag_unrecorded": ("    st.tagged[id] = name\n", ""),
    "tag_id_only": ("st.tagged[id] == name then return false end", "st.tagged[id] ~= nil then return false end"),
    "tag_anonymous": ("    if not (id and name) or st.tagged[id] == name", "    if st.tagged[id] == name"),
    "prune_none": ("    pcall(prune_tagged)\n", ""),
    "prune_all": ("p:alive() then keep[id] = st.tagged[id] end", "p:alive() and false then keep[id] = st.tagged[id] end"),
    "prune_dead_kept": ("IsStalker(nil, p:clsid()) and p:alive() then keep", "IsStalker(nil, p:clsid()) then keep"),
    "load_tagged_unchecked": ('"spots", "tagged", "kits" }', '"spots", "kits" }'),
    "load_kits_unchecked": ('"tagged", "kits" }', '"tagged" }'),
    "kit_every_time": (" or st.kits[info] then return false end", " then return false end"),
    "kit_unrecorded": ("    st.kits[info] = true\n", ""),
    "kit_any_info": (' or not info:find(KIT) or', " or"),
    "kit_pattern_loose": ('local KIT = "_upgrade_tier_%d+$"', 'local KIT = "_upgrade_tier_"'),
    "kit_type_unchecked": ('    if type(info) ~= "string" or not info:find(KIT)', "    if not info:find(KIT)"),
    "kit_no_search": ('    earn("st_arsenal_search_earned_kit")', "    local _ = 0"),
    "kit_plain_message": ('    earn("st_arsenal_search_earned_kit")', "    earn()"),
    "kit_unregistered": ('    RegisterScriptCallback("actor_on_info_callback", actor_on_info_callback)\n', ""),
    "kit_unguarded": ("    local ok, err = pcall(on_info, info)", "    local ok, err = true, on_info(info)"),
    "kit_silent": ('    if not ok then printf("! Arsenal tracking: an info', '    if false then printf("! Arsenal tracking: an info'),
    "told_untracked": ("    if w and st.tracked[w.k] then", "    if w then"),
    "pcall_per_object": ("    pcall(one, se)", "    one(se)"),
    "month_math": ("math.floor((153 * mm + 2) / 5)", "(mm * 31)"),
    "stale_threshold": ("    return hours_since(s.when) >= STALE", "    return hours_since(s.when) > STALE"),
    "load_version": ("(type(d) == \"table\" and d.v == VERSION) and d or fresh()", "type(d) == \"table\" and d or fresh()"),
    "camp_untranslated": ('    return (s and s ~= "" and s ~= key) and s or nil', "    return s"),
    "rumor_vague": ("    if p == HINTS then return string.format(T(\"st_arsenal_rumor_spot_vague\")",
                    "    if false then return string.format(T(\"st_arsenal_rumor_spot_vague\")"),
}


def main():
    src = SRC
    mutant = sys.argv[1] if len(sys.argv) > 1 else None
    if mutant:
        old, new = MUTANTS[mutant]
        assert src.count(old) == 1, old
        src = src.replace(old, new)
    lua = L.LuaRuntime(unpack_returned_tuples=True)
    lua.execute(STUBS)
    m = lua.eval("function(src) local env = setmetatable({}, {__index = _G}); local f = assert(loadstring(src)); "
                 "setfenv(f, env); f(); return env end")(src)
    g = lua.globals()
    fails = []

    def check(cond, what):
        print(("ok    " if cond else "FAIL  ") + what)
        if not cond:
            fails.append(what)

    def run(fn):
        try:
            return fn()
        except Exception as err:
            return "error: %s" % str(err)[:120]

    M = lambda k: g.MODELS[k]
    news = lambda: [g.NEWS[i] for i in range(1, len(g.NEWS) + 1)]

    def fresh():
        m.reset()
        lua.execute("NEWS = {}; PREC = 2; NOW = { 2012, 6, 10, 12, 0 }; LISTED = {}; world()")

    # tracked guns whose mod is gone, whose model goes by another section now, or that only the
    # jailbreak listed
    fresh()
    run(lambda: m.on_game_start())
    first_update = lambda: g.CB["actor_on_first_update"] and run(lambda: g.CB["actor_on_first_update"]())
    for k in ("wpn_ak74", "wpn_pm", "wpn_toz34"):
        m.set_tracked(M(k), True)
    m.on_pda(lua.table_from({"faction": "dolg", "rank": "veteran", "lvl": "l02_garbage"}))
    lua.execute("GONE = MODELS.wpn_pm; MODELS.wpn_pm = nil")
    first_update()
    n = m.count()
    ok = run(lambda: m.set_tracked(M("wpn_vintorez"), True))
    lua.execute("MODELS.wpn_pm = GONE")
    check(n == 2 and ok is True and m.tracked(M("wpn_pm")),
          "a tracked gun whose mod is gone takes no place, and is tracked again with its mod back: %s %s" % (n, ok))
    m.set_tracked(M("wpn_vintorez"), False)
    lua.execute("""
        OLD = MODELS.wpn_ak74
        MODELS.wpn_ak74 = nil
        MODELS.wpn_ak74_new = { sec = "wpn_ak74_new", name = "AK-74", cat = "rifles", variants = OLD.variants }
        MOVED = { wpn_ak74 = "wpn_ak74_new" }""")
    first_update()
    check(m.tracked(M("wpn_ak74_new")) and len(m.spots(M("wpn_ak74_new"))) == 1 and m.count() == 3,
          "a model that goes by another section now: still tracked, its sightings with it, in one place: %s %s"
          % (m.tracked(M("wpn_ak74_new")), m.count()))
    lua.execute("MODELS.wpn_ak74_new, MODELS.wpn_ak74, MOVED = nil, OLD, nil")
    fresh()
    m.set_tracked(M("wpn_rpg7"), True)
    lua.execute("LISTED.wpn_rpg7 = false")
    check(m.count() == 0, "one the player no longer knows of (tracked with the jailbreak on) takes no place")

    # the tracked guns, by name, for their page
    fresh()
    for k in ("wpn_toz34", "wpn_ak74", "wpn_rpg7"):
        m.set_tracked(M(k), True)
    lua.execute("LISTED.wpn_rpg7 = false")
    names = [e.name for e in run(lambda: m.list()).values()]
    check(names == sorted(names) and len(names) == 2 == m.count(), "the guns tracked, by name, as many as are counted: %s" % names)

    # what can be tracked, and how many
    fresh()
    check(m.trackable(M("wpn_ak74")) and m.trackable(M("wpn_pm")) and not m.trackable(M("wpn_knife"))
          and not m.trackable(M("ammo_9x19_fmj")), "a gun can be tracked; a knife or a round cannot")
    lua.execute("LISTED.wpn_rpg7 = false")
    check(not m.trackable(M("wpn_rpg7")) and not run(lambda: m.set_tracked(M("wpn_rpg7"), True)),
          "only a gun the player knows of")
    ok = [run(lambda k=k: m.set_tracked(M(k), True)) for k in ("wpn_ak74", "wpn_pm", "wpn_toz34")]
    full = lua.eval("function(m, e) local a, b = m.set_tracked(e, true); return tostring(a) .. ' ' .. tostring(b) end")(
        m, M("wpn_vintorez"))
    check(ok == [True, True, True] and full == "false full" and m.count() == 3 and not m.tracked(M("wpn_vintorez")),
          "up to three guns; a fourth is refused as full: %s %s" % (ok, full))
    lua.execute("NOW[4] = 12")
    run(lambda: m.on_pda(lua.table_from({"faction": "dolg", "rank": "veteran", "lvl": "l02_garbage"})))
    had = len(m.spots(M("wpn_ak74")))
    check(run(lambda: m.set_tracked(M("wpn_ak74"), False)) is True and not m.tracked(M("wpn_ak74"))
          and had == 1 and len(m.spots(M("wpn_ak74"))) == 0,
          "a gun no longer tracked forgets its sightings: %s" % had)

    # who carries a tracked gun now
    fresh()
    m.set_tracked(M("wpn_ak74"), True)
    m.set_tracked(M("wpn_pm"), True)
    all_ = run(lambda: m.carriers())
    ak = all_["wpn_ak74"] if not isinstance(all_, str) else None
    ids = sorted(c.id for c in ak.values()) if ak else all_
    check(ids == [10, 11], "the AK-74's carriers: the Duty fighter (his has a 1P29 on) and the bandit, once though he "
                           "has two; not a body, a squadless fighter, the actor, a zombie or a gun on the ground: %s" % ids)
    ivan = [c for c in ak.values() if c.id == 10][0] if ak else None
    vasya = [c for c in ak.values() if c.id == 11][0] if ak else None
    check(ivan is not None and (ivan.name, ivan.faction, ivan.rank, ivan.lvl, ivan.smart, ivan.to)
          == ("Ivan Petrenko", "dolg", "experienced", "l02_garbage", "gar_smart_terrain_3_5", "agr_smart_terrain_1_6")
          and ivan.at.gv == 100 and ivan.at.x == 1.0,
          "a carrier: his name, faction, rank, level, his squad's camp and where it is headed, his place")
    check(vasya is not None and vasya.smart == "agr_smart_terrain_1_6" and vasya.to is None,
          "a squad at the camp it was sent to is headed nowhere")
    pm = all_["wpn_pm"] if not isinstance(all_, str) else None
    check(pm is not None and [c.id for c in pm.values()] == [15] and pm[1].to is None and pm[1].lvl == "l01_escape",
          "the PM's carrier too, in the same pass")

    # a PDA's package
    fresh()
    m.set_tracked(M("wpn_ak74"), True)
    m.set_tracked(M("wpn_pm"), True)
    n = run(lambda: m.on_pda(lua.table_from({"faction": "dolg", "rank": "veteran", "lvl": "l03_agroprom"})))
    s = m.spots(M("wpn_ak74"))
    check(n == 1 and len(s) == 1 and s[1].name == "Vasya" and s[1].by == "pda" and len(m.spots(M("wpn_pm"))) == 0,
          "a PDA from the Agroprom knows of the bandit there, and of no PM (nobody on its level or in its faction): %s" % n)
    check(len(g.NEWS) == 1 and news()[0] == "Last spotted, AK-74. Just now: Bandit fighter Vasya, Agroprom. Institute",
          "and says so on the PDA: %s" % news())
    n = run(lambda: m.on_pda(lua.table_from({"faction": "freedom", "rank": "veteran", "lvl": "l02_garbage"})))
    check(n == 2 and m.spots(M("wpn_ak74"))[1].name == "Ivan Petrenko" and m.spots(M("wpn_pm"))[1].name == "Fred",
          "a Freedom PDA from the Garbage: the Duty fighter there; Freedom's own with a PM, though on another level")
    n = run(lambda: m.on_pda(lua.table_from({"faction": "stalker", "rank": "veteran", "lvl": "l01_escape"})))
    check(n == 1 and len(m.spots(M("wpn_ak74"))) == 2, "a Loner PDA from Cordon: only the PM there")
    for _ in range(3):
        m.on_pda(lua.table_from({"faction": "dolg", "rank": "veteran", "lvl": "l02_garbage"}))
    s = m.spots(M("wpn_ak74"))
    check(len(s) == 3, "at most three sightings of a gun are kept: %d" % len(s))
    lua.execute("NOW[4] = 15")
    m.on_pda(lua.table_from({"faction": "dolg", "rank": "veteran", "lvl": "l03_agroprom"}))
    s = m.spots(M("wpn_ak74"))
    check(s[1].name == "Vasya" and s[1].when.h == 15, "the newest first")
    fresh()
    before = g.PASSES
    check(run(lambda: m.on_pda(lua.table_from({"faction": "dolg", "lvl": "l02_garbage"}))) == 0 and g.PASSES == before,
          "nothing tracked: no sighting, and no look through the Zone")

    # the rumor talk
    fresh()
    m.set_tracked(M("wpn_ak74"), True)
    w = run(lambda: m.word_for(lua.table_from({"faction": "bandit", "rank": "novice", "lvl": "l03_agroprom"})))
    check(not isinstance(w, str) and w is not None and w.k == "wpn_ak74" and w.c.id == 11 and w.vague,
          "a novice in the Agroprom has word of the bandit there, vaguely")
    t = run(lambda: m.rumor_text(w))
    check(t == "Heard a Bandit fighter has the AK-74 you're after, in Agroprom.", "a vague word: his faction and level: %s" % t)
    run(lambda: m.told(w))
    s = m.spots(M("wpn_ak74"))
    check(len(s) == 1 and s[1].by == "talk" and s[1].vague and m.line(s[1]) == "Just now: a Bandit fighter, in Agroprom",
          "told: kept as a sighting that says no more than he could: %s" % (m.line(s[1]) if len(s) else None))
    w = m.word_for(lua.table_from({"faction": "dolg", "rank": "veteran", "lvl": "l02_garbage"}))
    t = run(lambda: m.rumor_text(w))
    check(t == "Saw Duty fighter Ivan Petrenko with the AK-74 you're after: Garbage. Train Depot. "
               "His squad was headed for Agroprom. Institute.", "a veteran's word: who, where, headed where: %s" % t)
    check(m.word_for(lua.table_from({"faction": "ecolog", "rank": "veteran", "lvl": "l01_escape"})) is None,
          "no word from one who could know of nobody")
    m.set_tracked(M("wpn_ak74"), False)
    run(lambda: m.told(w))
    check(len(m.spots(M("wpn_ak74"))) == 0, "a word told of a gun no longer tracked is not kept")

    # network searches: earned, spent
    fresh()
    m.set_tracked(M("wpn_ak74"), True)
    m.set_tracked(M("wpn_toz34"), True)
    r = lua.eval("function(m, e) local a, b = m.search(e); return tostring(a) .. ' ' .. tostring(b) end")
    check(r(m, M("wpn_ak74")) == "nil none", "no search in hand: nothing")
    for _ in range(24):
        m.on_entry()
    e24 = m.searches()
    m.on_entry()
    left_e, left_t = m.next_search()
    check(e24 == 0 and m.searches() == 1 and left_e == 25 and any("network search earned (1" in x for x in news()),
          "one search for every 25 models learned, announced: %s %s" % (e24, m.searches()))
    for i in range(49):
        m.on_tag(1000 + i, "Fighter %d" % i)
    t49 = m.searches()
    m.on_tag(1049, "Fighter 49")
    check(t49 == 1 and m.searches() == 2, "and one for every 50 fighters identified")
    check(r(m, M("wpn_toz34")) == "nil nobody" and m.searches() == 2,
          "a search for a gun nobody carries now finds nothing, and is kept")
    found = run(lambda: m.search(M("wpn_ak74")))
    check(not isinstance(found, str) and found is not None and found.by == "search" and m.searches() == 1
          and found.id in (10, 11), "a search spent: a sighting from anywhere in the Zone")
    check(r(m, M("wpn_vintorez")) == "nil none" and m.searches() == 1, "not for a gun that isn't tracked")

    # each fighter identified counts once, however often II identifies him (it does again once his
    # tag fades), and two in turn no more; one whose id another fighter has now counts as him; a
    # tag without an id or a name, not at all
    fresh()
    first = m.on_tag(10, "Ivan Petrenko")
    again = [m.on_tag(10, "Ivan Petrenko"), m.on_tag(11, "Vasya"), m.on_tag(10, "Ivan Petrenko"), m.on_tag(11, "Vasya")]
    left = m.next_search()[1]
    check(first is True and again == [False, True, False, False] and left == 48,
          "each fighter counts once, however often and in whatever turn identified: %s %s" % (again, left))
    other = m.on_tag(10, "Someone Else")
    anon = [run(lambda: m.on_tag(None, "Nobody")), run(lambda: m.on_tag(16, None))]
    check(other is True and anon == [False, False] and m.next_search()[1] == 47,
          "an id the game gave another fighter counts as him; a tag with no id or name, not at all: %s %s"
          % (other, anon))

    # a tool kit to a mechanic: his upgrade tier, and a search besides; each tier once
    fresh()
    run(lambda: m.on_game_start())
    lua.execute("PRINTED = {}")
    cb = g.CB["actor_on_info_callback"]
    esc1 = "esc_smart_terrain_5_7_loner_mechanic_stalker_upgrade_tier_1"
    first = run(lambda: m.on_info(esc1))
    check(first is True and m.searches() == 1 and news() == ["For the kit: a network search earned (1 in hand)"],
          "a mechanic's tier given for a tool kit: a search, told as the kit's: %s %s" % (first, news()))
    again = run(lambda: m.on_info(esc1))
    run(lambda: cb(None, esc1))
    check(again is False and m.searches() == 1, "the same tier again: nothing more: %s" % again)
    run(lambda: cb(None, "zat_stancia_mech_merc_upgrade_tier_3"))
    check(m.searches() == 2, "the game's info callback, registered at start, counts a tier as it comes")
    others = [run(lambda i=i: m.on_info(i)) for i in (
        "esc_smart_terrain_5_7_loner_mechanic_stalker_task_1", "bar_upgrade_tier_x", "x_upgrade_tier_1_done",
        "upgrade_tier", None, 5)]
    check(others == [False] * 6 and m.searches() == 2 and m.next_search() == (25, 50),
          "any other info, or none, earns nothing and counts toward nothing: %s" % others)
    lua.execute("PRINTED = {}")
    m.state().kits = None
    out = run(lambda: cb(None, "red_greh_tech_upgrade_tier_2"))
    printed = [g.PRINTED[i] for i in range(1, len(g.PRINTED) + 1)]
    check(out is None and len(printed) == 1 and "red_greh_tech_upgrade_tier_2" in printed[0],
          "an info that fails in the callback is logged, not thrown at the game: %s %s" % (out, printed))

    # a sighting in words, by precision
    fresh()
    m.set_tracked(M("wpn_ak74"), True)
    m.set_tracked(M("wpn_pm"), True)
    m.on_pda(lua.table_from({"faction": "dolg", "rank": "veteran", "lvl": "l02_garbage"}))
    m.on_pda(lua.table_from({"faction": "freedom", "rank": "veteran", "lvl": "l01_escape"}))
    ivan = m.spots(M("wpn_ak74"))[1]
    fred = m.spots(M("wpn_pm"))[1]
    lua.execute("PREC = 1")
    check(m.line(ivan) == "Just now: a Duty fighter, in Garbage", "hints: his faction and level: %s" % m.line(ivan))
    lua.execute("PREC = 2")
    check(m.line(ivan) == "Just now: Duty fighter Ivan Petrenko, Garbage. Train Depot; headed for Agroprom. Institute",
          "standard: who, the camp, where his squad was headed: %s" % m.line(ivan))
    check(m.line(fred) == "Just now: Freedom fighter Fred, near vertex 300",
          "a camp the game has no name for: the place in words: %s" % m.line(fred))
    lua.execute("PREC = 7")
    check(m.line(ivan).startswith("Just now: Duty fighter Ivan Petrenko"), "a setting out of range: standard")
    lua.execute("PREC = 3")
    check(m.line(ivan) == "Just now: Duty fighter Ivan Petrenko, Garbage. Train Depot; headed for Agroprom. Institute. "
                         "Now: Garbage. Train Depot", "precise: where he is now too: %s" % m.line(ivan))
    lua.execute("OBJS[10].alive = function() return false end")
    check(m.line(ivan).endswith(". No longer about"), "precise, and he has died: no longer about")
    lua.execute("npc(10, 'Someone Else', 'dolg', 'novice', 100, 600)")
    check(m.line(ivan).endswith(". No longer about"), "precise, and his id is another fighter's now: no longer about")

    # how old a sighting is
    fresh()
    m.set_tracked(M("wpn_ak74"), True)
    lua.execute("NOW = { 2012, 6, 30, 23, 0 }")
    m.on_pda(lua.table_from({"faction": "dolg", "rank": "veteran", "lvl": "l02_garbage"}))
    s = m.spots(M("wpn_ak74"))[1]
    lua.execute("PREC = 2")
    ages = []
    for now, want in (("{ 2012, 7, 1, 0, 0 }", "An hour ago"), ("{ 2012, 7, 1, 4, 30 }", "5 hours ago"),
                      ("{ 2012, 7, 2, 1, 0 }", "A day ago"), ("{ 2012, 7, 3, 23, 0 }", "3 days ago")):
        lua.execute("NOW = %s" % now)
        ages.append(m.line(s).split(":")[0] == want)
    check(all(ages), "its age, over a month's end: an hour, 5 hours, a day, 3 days: %s" % ages)
    lua.execute("NOW = { 2012, 7, 2, 22, 59 }")
    young = m.stale(s)
    lua.execute("NOW = { 2012, 7, 2, 23, 0 }")
    check(not young and m.stale(s), "stale after 48 hours")

    # a failing object doesn't stop the look through the Zone
    fresh()
    m.set_tracked(M("wpn_ak74"), True)
    all_ = run(lambda: m.carriers())
    check(not isinstance(all_, str) and len(all_["wpn_ak74"]) == 2, "an object that fails is passed over: %s" % (
        all_ if isinstance(all_, str) else len(all_["wpn_ak74"])))

    # the save
    fresh()
    run(lambda: m.on_game_start())
    m.set_tracked(M("wpn_ak74"), True)
    m.on_pda(lua.table_from({"faction": "dolg", "rank": "veteran", "lvl": "l02_garbage"}))
    m.on_entry()
    # identified: a living fighter, a dead one, one gone from the Zone, an id that is a gun's now
    for i, name in ((10, "Ivan Petrenko"), (12, "Dead Man"), (999, "Gone"), (20, "Not A Fighter")):
        m.on_tag(i, name)
    m.on_info("bar_visitors_stalker_mechanic_upgrade_tier_1")
    md = lua.eval("{}")
    run(lambda: g.CB["save_state"](md))
    kept = sorted(k for k in md.arsenal_tracking.tagged.keys()) if md.arsenal_tracking else None
    check(kept == [10], "the save keeps only the living fighters identified: %s" % kept)
    m.reset()
    run(lambda: g.CB["load_state"](md))
    check(m.tracked(M("wpn_ak74")) and len(m.spots(M("wpn_ak74"))) == 1 and m.next_search()[0] == 24
          and m.next_search()[1] == 46 and m.on_tag(10, "Ivan Petrenko") is False and m.searches() == 1
          and m.on_info("bar_visitors_stalker_mechanic_upgrade_tier_1") is False,
          "saved and loaded: what is tracked, its sightings, the counts toward a search, who was identified, "
          "the searches in hand and the tiers counted")
    run(lambda: g.CB["load_state"](lua.eval("{}")))
    check(m.count() == 0 and m.searches() == 0, "a save without any: a fresh start")
    run(lambda: g.CB["load_state"](lua.eval("{ arsenal_tracking = { v = 99, tracked = { wpn_ak74 = true } } }")))
    check(m.count() == 0, "a save of another version: a fresh start")
    run(lambda: g.CB["load_state"](lua.eval(
        "{ arsenal_tracking = { v = 1, tracked = 5, searches = 'x', tagged = 'y', kits = 'z' } }")))
    check(m.count() == 0 and m.searches() == 0 and run(lambda: m.on_entry()) is None
          and run(lambda: m.on_tag(10, "Ivan Petrenko")) is True
          and run(lambda: m.on_info("bar_visitors_stalker_mechanic_upgrade_tier_1")) is True,
          "a damaged record: its parts made whole")
    run(lambda: g.CB["load_state"](lua.eval(
        "{ arsenal_tracking = { v = 1, tracked = {}, spots = {}, searches = 2, entries = 3, tags = 4, tagged = {} } }")))
    check(m.searches() == 2 and run(lambda: m.on_info("bar_visitors_stalker_mechanic_upgrade_tier_1")) is True
          and m.searches() == 3, "a save from before tiers were counted: kept, and a tier counts from now on")

    print("\n%d failed" % len(fails))
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
