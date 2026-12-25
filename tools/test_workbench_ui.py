"""Run Workbench's page (ui_arsenal_workbench.script) on the real arsenal_workbench.script, with
test_workbench's stand-ins for the engine, GAMMA's toolkit and Arsenal's data, plus stand-ins for
the engine's widgets; and arsenal_pages.script, the switch and the router. Checks: every layout
element the page asks for is in ui_arsenal.xml; the items carried and the models planned, under
their headings; the tree in the toolkit's places, each cell marked by its state, the kit it takes
with how many the player holds; a click plans or unplans and the card, the kits and the list
follow; the details under the cursor; attachments; Clear; Install only where it can go; the
switch (Compare's tab too), Back, the flat window; and the router, which claims Workbench's and
Compare's sections.

    python test_workbench_ui.py            the real scripts
    python test_workbench_ui.py MUTANT     a broken copy (see MUTANTS); the run must fail
"""
import io
import os
import re
import sys
import xml.etree.ElementTree as ET

from lua_jit import L

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import test_workbench as TW  # noqa: E402

GD = os.path.join(HERE, "..", "gamedata")
PAGE = io.open(os.path.join(GD, "scripts", "ui_arsenal_workbench.script"), encoding="latin-1").read()
DATA = io.open(os.path.join(GD, "scripts", "arsenal_workbench.script"), encoding="latin-1").read()
PAGES = io.open(os.path.join(GD, "scripts", "arsenal_pages.script"), encoding="latin-1").read()
MODXML = io.open(os.path.join(GD, "scripts", "modxml_arsenal.script"), encoding="latin-1").read()
XML = io.open(os.path.join(GD, "configs", "ui", "ui_arsenal.xml"), encoding="cp1251").read()
STRINGS = dict(re.findall(r'<string id="([^"]+)">\s*<text>(.*?)</text>',
                          io.open(os.path.join(GD, "configs", "text", "eng", "st_arsenal.xml"), encoding="cp1251").read(),
                          re.S))

WIDGETS = r"""
local SIZES, STRINGS = ...
local W = {}
W.__index = W
-- Who owns a window, as in the engine: one made with a parent is the parent's (a scroll view's
-- item, if the parent is one), and goes with it; a scroll view frees what it owns on Clear, a
-- list box its items on RemoveAll. A freed window is dead: any method on it is an error, as is
-- freeing it twice or attaching a window twice.
local FREED = { __index = function(t, k) error("a freed window used: " .. tostring(rawget(t, "path")) .. ":" .. tostring(k), 2) end }
function free(w)
    if rawget(w, "freed") then error("a window freed twice: " .. tostring(rawget(w, "path")), 2) end
    rawset(w, "freed", true)
    for _, c in ipairs(rawget(w, "children") or {}) do if rawget(c, "autodelete") then free(c) end end
    for _, c in ipairs(rawget(w, "content") or {}) do if rawget(c, "autodelete") then free(c) end end
    for _, c in ipairs(rawget(w, "items") or {}) do free(c) end
    setmetatable(w, FREED)
end
function new_widget(path, parent)
    local s = SIZES[path] or { 0, 0, 10, 10 }
    local w = setmetatable({ path = path, x = s[1], y = s[2], w = s[3], h = s[4], children = {}, shown = true,
                             enabled = true }, W)
    if parent and parent.scroll then
        parent:AddWindow(w, true)
    elseif parent then
        w.autodelete, w.owner = true, parent
        if parent.children then table.insert(parent.children, w) end
    end
    w.parent = parent
    return w
end
function W:SetText(t) self.text = t end
function W:GetText() return self.text end
function W:SetTextColor(c) self.color = c end
function W:SetWndPos(v) self.x, self.y = v.x, v.y end
function W:GetWndPos() return { x = self.x, y = self.y } end
function W:SetWndSize(v) self.w, self.h = v.x, v.y end
function W:GetWidth() return self.w end
function W:GetHeight() return self.h end
function W:AdjustHeightToText() self.h = 18 * math.max(1, math.ceil(#(self.text or "") * 8 / math.max(self.w, 1))) end
function W:InitTexture(t) self.tex = t end
function W:SetTextureRect(r) self.rect = r end
function W:SetStretchTexture(b) end
function W:SetTextureColor(c) self.tcolor = c end
function W:Show(b) self.shown = b end
function W:IsShown() return self.shown ~= false end
function W:Enable(b) self.enabled = b end
function W:IsEnabled() return self.enabled ~= false end
function W:TextControl() return self end
function W:SetAutoDelete(b) self.autodelete = b end
function W:GetCheck() return self.checked == true end
function W:SetCheck(v) self.checked = v == true end
function W:IsCursorOverWindow() return HOVER == self end
function W:AddExistingItem(item)
    if item.owner then error("an item attached twice", 2) end
    item.owner, item.autodelete = self, true
    self.items = self.items or {}
    table.insert(self.items, item)
end
function W:RemoveAll()
    for _, it in ipairs(self.items or {}) do free(it) end
    self.items = {}
    self.sel = nil
end
function W:GetSize() return #(self.items or {}) end
function W:SetSelectedIndex(i) self.sel = i end
function W:GetSelectedItem() return self.sel and self.items[self.sel + 1] end
-- a scroll view scrolls to its top as it is cleared (CUIScrollView::Clear), and reaches as far as
-- its content runs past it
function W:Clear()
    for _, w in ipairs(self.content or {}) do
        w.owner = nil
        if w.autodelete then free(w) end
    end
    self.content = {}
    self.scroll_pos = 0
end
function W:GetCurrentScrollPos() return self.scroll_pos or 0 end
local function reach(self)
    local h = 0
    for _, w in ipairs(self.content or {}) do h = h + (w.h or 0) end
    return math.max(0, h - self.h)
end
-- the engine measures the view and keeps the position within it (CUIScrollView::SetScrollPos)
function W:SetScrollPos(p) self.scroll_pos = math.max(0, math.min(p, reach(self))) end
-- what a script reads; max_read stands for the 1 the tree's read gave in game (2026-10-31)
function W:GetMaxScrollPos() return self.max_read or reach(self) end
function W:AddWindow(w, auto)
    if w.owner then error("a window attached twice: " .. tostring(w.path), 2) end
    if auto then w.autodelete = true end
    w.owner = self
    self.content = self.content or {}
    table.insert(self.content, w)
end

-- ui_arsenal.xml must have every element asked for
CScriptXmlInit = function()
    local x = {}
    function x:ParseFile(f) self.file = f end
    local function init(self, path, parent)
        if self.file == "ui_arsenal.xml" and not SIZES[path] then error("no element '" .. path .. "' in the layout", 2) end
        return new_widget(path, parent)
    end
    x.InitTextWnd, x.InitStatic, x.InitCheck, x.Init3tButton, x.InitListBox = init, init, init, init, init
    function x:InitScrollView(path, parent)
        local w = init(self, path, parent)
        w.scroll = true
        return w
    end
    return x
end
function class(name)
    return function(base)
        local cls = setmetatable({}, { __index = base })
        cls.__index = cls
        setmetatable(cls, { __index = base, __call = function(c, ...)
            local o = setmetatable({ children = {} }, c)
            if c.__init then c.__init(o, ...) end
            return o
        end })
        _G[name] = cls
        return cls
    end
end
function super() end
CUIListBoxItem = setmetatable({ children = {} }, { __index = W })
CUIListBoxItem.__index = CUIListBoxItem
CUIScriptWnd = setmetatable({}, { __index = W })
function CUIScriptWnd.Update(self) end
function CUIScriptWnd:Register(w, name) self.registered = self.registered or {}; self.registered[name] = w end
function CUIScriptWnd:AddCallback(name, ev, fn, obj)
    self.cb = self.cb or {}
    self.ncb = self.ncb or {}
    self.ncb[name] = (self.ncb[name] or 0) + 1
    self.cb[name] = function() fn(obj) end
end
function CUIScriptWnd:SetWndRect(r) self.rect = r.r end
function CUIScriptWnd:ShowDialog(b) self.dialog_shown = true end
function CUIScriptWnd:HideDialog() self.dialog_shown = false end
function CUIScriptWnd:IsShown() return self.dialog_shown == true end
function CUIScriptWnd.OnKeyboard(self, dik, action) return false end
DIK_keys = { DIK_ESCAPE = 1, DIK_F7 = 65, DIK_A = 30 }
-- MCM's "PDA notifications", on until a case turns it off; the credit line as arsenal_mcm makes it
NEWS_ON = true
-- MCM's jailbreak, off until a case turns it on
JAILBREAK = false
arsenal_mcm = { flat_key = function() return DIK_keys.DIK_F7 end,
    credit = function() return "Arsenal v1.2.1 by Windwalker" end,
    news = function() return NEWS_ON end,
    set_news = function(on) NEWS_ON = on end,
    jailbreak = function() return JAILBREAK end }
function vector2() return { set = function(self, x, y) self.x, self.y = x, y; return self end } end
function Frect() return { set = function(self, a, b, c, d) self.r = { a, b, c, d }; return self end } end
function GetARGB(a, r, g, b) return string.format("%d,%d,%d,%d", a, r, g, b) end
ui_events = { BUTTON_CLICKED = 1, LIST_ITEM_SELECT = 2, LIST_ITEM_CLICKED = 3, WINDOW_KEY_PRESSED = 6 }
utils_xml = { is_widescreen = function() return true end }
arsenal_theme = { argb = function(role, a) return a and (role .. "@" .. a) or role end,
                  markup = function(role) return "<" .. role .. ">" end,
                  set_active = function(btn, on) btn.active = on end }
-- the string table trims a text's ends, as the engine does (" or " comes back as "or")
game.translate_string = function(k)
    local s = STRINGS[k]
    if s then return (s:gsub("^%s+", ""):gsub("%s+$", "")) end
    return (k:gsub("^st_", ""))
end
db.actor.alive = function() return ALIVE end
ALIVE = true
-- the toolkit's property functors: a line per property
inventory_upgrades = { prop = function(stats, prop) return "line " .. prop .. " of " .. stats end }
SEC.prop_recoil = { functor = "inventory_upgrades.prop" }
SEC.prop_dispersion = { functor = "inventory_upgrades.prop" }
arsenal_data.icon = function(sec) return "ui_icons_" .. sec, { x1 = 0, y1 = 0, w = 100, h = 50 } end
for _, k in ipairs({ "1_internal", "1_external", "1_optical", "2_internal", "2_external", "2_optical", "3_internal",
                    "3_external", "3_optical" }) do
    SEC["upgr_w_" .. k] = { inv_name = "st_kit_" .. k }
end
"""

MUTANTS = {
    "wb_silence_unpainted": ("function WorkbenchPDA:Reset(want)\n    self:PaintFooter()\n", "function WorkbenchPDA:Reset(want)\n"),
    "wb_silence_inverted": ("arsenal_mcm.set_news(not self.silence:GetCheck())", "arsenal_mcm.set_news(self.silence:GetCheck())"),
    "wb_no_credit": ("    self.credit:SetText(arsenal_mcm.credit())\n", ""),
    "wb_jailbreak_unlit": ("    self.jailbreak:Show(jb)\n", "    self.jailbreak:Show(false)\n"),
    "wb_jailbreak_always": ("local jb = arsenal_mcm.jailbreak() == true", "local jb = true"),
    "wb_jailbreak_uncolored": ('        self.jailbreak:SetTextureColor(theme.argb("warn"))\n', ""),
    "wb_suit_card_into_footer": ("local CARD_H, CARD_H_ARMOR = 200, 346", "local CARD_H, CARD_H_ARMOR = 200, 374"),
    "wb_gun_card_into_rows": ("local CARD_H, CARD_H_ARMOR = 200, 346", "local CARD_H, CARD_H_ARMOR = 228, 346"),
    "no_headings": ('        if i == 1 and e.id then\n            self.list:AddExistingItem(WorkbenchRow(xml, nil, T("st_arsenal_wb_carried"), "dim"))\n        end\n', ""),
    "heading_selects": ("    if not item.key then\n        -- a heading: back to the item shown\n        self:FillList()\n        return\n    end\n", ""),
    "no_count": ('        local row = WorkbenchRow(xml, e.key, e.name, "body", n > 0 and ("+" .. n) or nil)',
                 '        local row = WorkbenchRow(xml, e.key, e.name, "body", nil)'),
    "want_ignored": ("    if want then\n        if want.id and ids[want.id] then", "    if false then\n        if want.id and ids[want.id] then"),
    "want_model_only": ("        elseif want.sec and secs[want.sec] then\n            key = \"id:\" .. secs[want.sec].id\n", ""),
    "no_valid": ("    self.plan = W.valid(self.t, self.installed, plan)", "    self.plan = plan"),
    "all_rows": ("        if t[r] and next(t[r]) then", "        if true then"),
    # the tree's rows: the scroll view's from the start, through every fill
    "tree_born_unowned": ('        local form = xml:InitStatic("wb_form", self.tree_view)', '        local form = xml:InitStatic("wb_form", nil)'),
    "tree_clear_frees": ("    for _, f in ipairs(self.forms) do\n        f.st:SetAutoDelete(false)\n    end\n", ""),
    "tree_rows_unowned": ("    view:AddWindow(f.st, true)", "    view:AddWindow(f.st, false)"),
    "tree_folded_dropped": ("        if not filled[r] then put_row(self.tree_view, f, false) end\n", ""),
    "tree_folded_open": ("    f.st:SetWndSize(vector2():set(f.w, open and f.h or 0))", "    f.st:SetWndSize(vector2():set(f.w, f.h))"),
    "tree_folded_shown": ("    f.st:Show(open)", "    f.st:Show(true)"),
    "tree_folded_first": ("        if filled[r] then put_row(self.tree_view, f, true) end\n    end\n    for r, f in ipairs(self.forms) do\n"
                          "        if not filled[r] then put_row(self.tree_view, f, false) end",
                          "        if not filled[r] then put_row(self.tree_view, f, false) end\n    end\n    for r, f in ipairs(self.forms) do\n"
                          "        if filled[r] then put_row(self.tree_view, f, true) end"),
    "tree_no_item": ("    local filled = {}\n    if self.t then", "    local filled = {}\n    if not self.t then return end\n    if self.t then"),
    "tree_error_escapes": ("        local ok, err = pcall(self.FillRows, self, self.t, filled)",
                           "        local ok, err = true, self:FillRows(self.t, filled)"),
    "empty_page_fails": ("    local fits = {}\n    if gun then\n        local _, plan = self:Lists()\n"
                         "        fits = arsenal_workbench.fits(e.sec, plan) or {}\n    end",
                         "    local _, plan = self:Lists()\n    local fits = gun and arsenal_workbench.fits(e.sec, plan) or {}"),
    "solo_unshifted": ("                    local dy = (cell.solo and c % 2 == 1) and SOLO_DY or 0", "                    local dy = 0"),
    "no_marks": ("                    s.mark:Show(MARKS[st] ~= nil)", "                    s.mark:Show(false)"),
    "no_later_mark": ('                    if st == "planned" and later[cell.section] then st = "later" end\n', ""),
    "kit_count_off": ("                        s.num:SetText(tostring(n))", "                        s.num:SetText(\"\")"),
    "card_now_only": ("        if r.plan_text and r.plan_text ~= r.now_text then", "        if false then"),
    "card_no_roles": ('cols[3]:SetTextColor(theme.argb((r.better == true and "good") or (r.better == false and "danger") or "body"))',
                      'cols[3]:SetTextColor(theme.argb("body"))'),
    "card_codes_kept": ('    return (s:gsub("%%c%[[^%]]*%]", ""))', "    return s"),
    "card_plan_now": ("    local ok, rows = pcall(arsenal_workbench.card, e.sec, now, plan, self.att_now, att)",
                      "    local ok, rows = pcall(arsenal_workbench.card, e.sec, now, now, self.att_now, att)"),
    "kits_held_ignored": ('            cell.num:SetTextColor(theme.argb(have >= k.n and "good" or "danger"))',
                          '            cell.num:SetTextColor(theme.argb("good"))'),
    "toggle_unsaved": ("    self.att = arsenal_workbench.fitted(self.cur.sec, ups, self.att)\n    self:Save()\n",
                       "    self.att = arsenal_workbench.fitted(self.cur.sec, ups, self.att)\n"),
    # W5: the tree back at its top after every click, as 1.8.5 had it; past its end; or kept for
    # an item shown anew
    "tree_scroll_lost": ("    self.tree_scroll = keep and self.tree_view:GetCurrentScrollPos() or nil", "    self.tree_scroll = nil"),
    # the clamp by GetMaxScrollPos the first fix had: a read of 1 holds the tree at its top
    "tree_scroll_trusts_max": ("    ctrl:SetScrollPos(math.max(0, pos))",
                               "    ctrl:SetScrollPos(math.max(0, math.min(pos, tonumber(ctrl:GetMaxScrollPos()) or pos)))"),
    "tree_scroll_on_new_item": ("    self.tree_scroll = keep and self.tree_view:GetCurrentScrollPos() or nil",
                                "    self.tree_scroll = self.tree_view:GetCurrentScrollPos()"),
    "tree_scroll_never_restored": ("    if self.tree_scroll then\n", "    if false then\n"),
    # M5: the details gone as soon as the cursor leaves the upgrade, or off the details panel too;
    # or kept stale through a redraw
    "info_panel_ignored": ("        if self.info:IsCursorOverWindow() then", "        if false then"),
    "no_grace": ("        if now - self.left_at < GRACE then return end\n", ""),
    "hover_kept_on_refresh": ("    self.hover, self.left_at = nil, nil\n    self:ShowInfo(nil)", "    self:ShowInfo(nil)"),
    # M6, M7: a planned opener named as missing; "or" without its spaces
    "parent_names_opener_in": ("        line((#names > 0 and not opener_in) and T(", "        line((#names > 0) and T("),
    "or_unspaced": ('        local sep = " " .. (T("st_arsenal_wb_or"):gsub("^%s+", ""):gsub("%s+$", "")) .. " "',
                    '        local sep = T("st_arsenal_wb_or")'),
    # W4: a suppressor or launcher left planned on a mount the plan lost
    "att_unfitted_on_click": ("    self.att = arsenal_workbench.fitted(self.cur.sec, ups, self.att)\n", ""),
    "att_unfitted_on_show": ("    self.att = W.fitted(e.sec, ups, att)", "    self.att = att"),
    # M8: what was left shown by the model, and with what is installed since
    "left_by_section": ("        if e.id and last and last.id == e.id and last.left then",
                        "        if last and last.sec == e.sec and last.left then"),
    "left_keeps_installed": ("                if not self.installed[u] then", "                if true then"),
    # W2: the page losing the gun it showed when it is made anew
    "moved_id_unused": ('    if moved and moved ~= self.cur.id then key = "id:" .. moved end\n', ""),
    "refused_silent": ("    if not plan then\n        self.hover = nil\n        self:ShowInfo({ cell = { r, c } })\n        return\n    end",
                       "    if not plan then\n        return\n    end"),
    "clear_keeps": ("    self.plan, self.att = {}, {}\n    self:Save()", "    self:Save()"),
    "install_always": ("    self.btn_install:Enable(why == nil)", "    self.btn_install:Enable(true)"),
    "install_unchecked": ("    if not e or arsenal_workbench.cannot_install(e.id, e.sec, self.plan) then", "    if not e then"),
    "hover_dead": ("    if key ~= self.hover then", "    if false then"),
    # what the cursor is over made into a table every frame, as 1.8.4 did
    "hover_garbage": ('    local key = (r0 and r0 .. "_" .. c0) or (a0 and "att" .. a0) or nil\n',
                      '    local over = (r0 and { cell = { r0, c0 } }) or (a0 and { att = a0 }) or nil\n'
                      '    local key = (r0 and r0 .. "_" .. c0) or (a0 and "att" .. a0) or nil\n'),
    "info_no_state": ('        line(T("st_arsenal_wb_state_" .. st), st == "installed" and "good" or (st == "planned" and "heading" or "dim"))',
                      "        line(nil)"),
    "info_no_props": ('    for _, s in ipairs(W.effects(cell, self.cur.id)) do line(s, "body") end', "    -- no lines"),
    "info_no_item": ("W.effects(cell, self.cur.id)", "W.effects(cell)"),
    "scope_cycle_stuck": ("        self.att.scope = list[cur % n + 1]", "        self.att.scope = list[cur]"),
    "names_long": ('            choice = s and short(name_of(s)) or T("st_arsenal_wb_att_none")',
                   '            choice = s and name_of(s) or T("st_arsenal_wb_att_none")'),
    "short_keeps_parens": ('    s = s:gsub("%s*%b()%s*$", "")', '    s = s'),
    "kits_no_more": ("        if k and more > 0 and i == MAX_KITS then", "        if false then"),
    "silencer_stuck": ("        local want = not on and mount.sec or false", "        local want = mount.sec"),
    # what is on a carried gun, by the engine's own names (1.1.0-1.8.0 asked for *_attached, which
    # game_object does not export, and saw nothing on)
    "silencer_unread": ("pcall(e.obj.weapon_is_silencer, e.obj)", "pcall(e.obj.weapon_is_silencer_attached, e.obj)"),
    "launcher_unread": ("pcall(e.obj.weapon_is_grenadelauncher, e.obj)",
                        "pcall(e.obj.weapon_is_grenadelauncher_attached, e.obj)"),
    "attached_unmounted": ("        if ok and sil and m.silencer then self.att_now.silencer = m.silencer.sec end",
                           "        if ok and sil then self.att_now.silencer = true end"),
    "switch_dead": ('    arsenal_pages.open("catalog")', "    -- nothing"),
    "page_not_pressed": ("    theme.set_active(self.page_workbench, true)\n", ""),
    "back_dead": ('        pda:SetActiveSubdialog("eptLauncher")', "        -- nowhere"),
    "pending_kept": ("    local want = pending\n    pending = nil\n    SINGLETON:Reset(want)", "    local want = pending\n    SINGLETON:Reset(want)"),
    "wb_back_unplaced": ("    self:PaintFooter()\n    arsenal_pages.show_back(self.back_row, self.flat)\n", "    self:PaintFooter()\n"),
    "wb_back_row_empty": ("arsenal_pages.back_row(self.btn_back, { self.btn_install })", "arsenal_pages.back_row(self.btn_back, {})"),
    # arsenal_pages
    "router_all": ("        if page then\n            return page_ui(page)", "        if true then\n            return page_ui(page)"),
    "router_unsafe": ("    local ok, ui = pcall(function() return script_of(page).get_ui() end)",
                      "    local ok, ui = true, script_of(page).get_ui()"),
    "router_no_compare": ('(section == PAGES.compare.tab and "compare")', "false"),
    "router_no_varargs": ("        return orig(section, ...)", "        return orig(section)"),
    "router_twice": ("    if wrapped or not (pda and pda.set_active_subdialog) then return end", "    if not (pda and pda.set_active_subdialog) then return end"),
    "open_no_item": ("        ui_arsenal_workbench.show_next(sec, id)", "        -- forgotten"),
    "open_flat_ignored": ("    if any then\n        script_of(page).open_flat()", "    if false then\n        script_of(page).open_flat()"),
    "open_flat_compare": ('    if page == "compare" then return ui_arsenal_compare end\n', ""),
    "wb_compare_dead": ('function WorkbenchPDA:OnComparePage()\n    arsenal_pages.open("compare")',
                        "function WorkbenchPDA:OnComparePage()\n    -- nothing"),
    "no_customize": ("    ui_arsenal.add_action(\"workbench\", {", "    local _ = ({"),
    "customize_unguarded": ("    local ok, err = pcall(add_customize)", "    local ok, err = true, add_customize()"),
    # arsenal_pages: Fatal Error's PDA
    "fe_absent": ("    if not fe then return true end", "    if not fe then return false end"),
    "fe_npc_pda": ('        if not device or device:section():find("itm_pda_") then return false end',
                   "        if not device then return false end"),
    "fe_charge": ("        if not item_device.is_pda_charged(true) then return false end\n", ""),
    "fe_charge_any": ("item_device.is_pda_charged(true)", "item_device.is_pda_charged()"),
    "fe_locked": ('        if ini_sys:r_bool_ex(device:section(), "encrypted") or (tonumber(fe.REBOOT) or 0) > 0 then return false end\n', ""),
    "fe_bios": ('        if ActorMenu.get_pda_menu():GetActiveSection() == "eptBios" then return false end\n', ""),
    "fe_bsod": ("        if fe_utils.is_bsod(device) then return false end\n", ""),
    "fe_guard": ('local guard = tonumber(script_local(fe, "process_pda_call", "reboot_protection")) or 0', "local guard = 0"),
    "fe_guard_unlocalized": ("    return rawget(mod, name)\n", "    return nil\n"),
    "fe_storm": ("        if not (guard > 0 or overclocked) and (xr_conditions.surge_started() or psi_storm_manager.is_started()) then",
                 "        if false then"),
    "fe_sarcophagus": ("        if SARCOPHAGUS[lvl] and locs.secret_errors ~= false and not overclocked then return false end\n", ""),
    "fe_jam": ("        if locs.monolith_hackers ~= false and (fe.MONOLITH_HACKERS or {})[lvl]", "        if false"),
    "fe_secret_switch": ("SARCOPHAGUS[lvl] and locs.secret_errors ~= false and", "SARCOPHAGUS[lvl] and"),
    "fe_jam_switch": ("if locs.monolith_hackers ~= false and (fe.MONOLITH", "if (fe.MONOLITH"),
    "fe_jam_free": ("JAM_FREE[get_actor_true_community()] or ", ""),
    "fe_fail_closed": ("tostring(works))\n    end\n    return true", "tostring(works))\n    end\n    return false"),
    "fe_warn_every": ("    if not warned then", "    if true then"),
    # modxml_arsenal: the tab buttons
    "dxml_old_names": (r'if not name:match("^ui[\\/]pda[%w_]*%.xml$") then return end',
                       r'if not name:match("^ui[\\/]pda_?%d*%.xml$") then return end'),
    "dxml_any_file": (r'if not name:match("^ui[\\/]pda[%w_]*%.xml$") then return end',
                      r'if not name:match("%.xml$") then return end'),
    "dxml_no_caption": ('if not (tab and xml:query("caption_static")[1]) then return end', "if not tab then return end"),
    "dxml_dup": ('if #xml:query("tab > button[id=" .. id .. "]") == 0 then', "if true then"),
    "dxml_visible_caption": ('<text_color><e a="0" r="0" g="0" b="0"/>', '<text_color><e a="255" r="0" g="0" b="0"/>'),
    "dxml_dialogs_twice": ('if #xml:query("dialog[id=arsenal_rumor]") == 0 then', "if true then"),
    "dxml_unguarded": ('        guarded("DXML " .. tostring(name), edit, name, xml)', "        edit(name, xml)"),
    "talks_unguarded": ('        guarded("the talks", add_talks, character_id, list)', "        add_talks(character_id, list)"),
    "guard_every_time": ("    if not ok and not said[tostring(err)] then", "    if not ok then"),
    "dxml_spot_twice": ('if #xml:query("arsenal_spotted") == 0 then', "if true then"),
    "dxml_spot_one_file": (r'"^ui[\\/]map_spots[_%d]*%.xml$"', r'"^ui[\\/]map_spots%.xml$"'),
    "dxml_spot_any_file": (r'"^ui[\\/]map_spots[_%d]*%.xml$"', r'"^ui[\\/]map_spots'+'"'),
    "dxml_spot_name": ('<level_map spot="arsenal_spotted_spot"/>', '<level_map spot="arsenal_spot"/>'),
    "dxml_spot_texture": (">arsenal_spot</texture>", ">arsenal_spotted</texture>"),
    "talks_twice": ('    if not list:has("arsenal_rumor") then list:add("arsenal_rumor") end', '    list:add("arsenal_rumor")'),
    "talks_gunsmith_anyone": ("        if list:has(d) then", "        if true then"),
}

PAGES_MUTANTS = {"router_all", "router_unsafe", "router_no_compare", "router_no_varargs", "router_twice", "open_no_item",
                 "open_flat_ignored", "open_flat_compare", "no_customize", "customize_unguarded",
                 "fe_absent", "fe_npc_pda", "fe_charge", "fe_charge_any", "fe_locked", "fe_bios", "fe_bsod", "fe_guard",
                 "fe_guard_unlocalized",
                 "fe_storm", "fe_sarcophagus", "fe_jam", "fe_jam_free", "fe_fail_closed", "fe_warn_every",
                 "fe_secret_switch", "fe_jam_switch"}
MODXML_MUTANTS = {"dxml_spot_twice", "dxml_spot_one_file", "dxml_spot_any_file", "dxml_spot_name", "dxml_spot_texture",
                  "dxml_old_names", "dxml_any_file", "dxml_no_caption", "dxml_dup", "dxml_dialogs_twice", "dxml_unguarded",
                  "dxml_visible_caption",
                  "talks_unguarded", "guard_every_time", "talks_twice", "talks_gunsmith_anyone"}

# Fatal Error as arsenal_pages meets it: the slotted PDA, its charge, encryption and reboot, the
# PDA's BIOS page, a crash, overclocking, the reboot guard (a local of process_pda_call, as in
# FE), storms, the level and the player's faction; each case sets one apart from a working PDA
FE = r"""
FE_PDA = {}
FE_ON = {}
local pda_obj = {}
function pda_obj:section() return FE_PDA.sec end
function pda_obj:has_upgrade(u) return FE_PDA.upgrades[u] == true end
db.actor.item_in_slot = function(self, n) return (n == 8 and FE_PDA.sec) and pda_obj or nil end
item_device = { is_pda_charged = function(actor_only) return actor_only == true and FE_ON.charged end }
ini_sys.r_bool_ex = function(self, sec, key) return key == "encrypted" and sec == FE_PDA.sec and FE_ON.encrypted end
local reboot_protection = 0
fatal_error_mcm = { REBOOT = 0, MONOLITH_HACKERS = { l10_radar = true } }
function fatal_error_mcm.process_pda_call() return reboot_protection end
function fe_guard(n) reboot_protection = n end
fe_utils = { is_bsod = function(o) return FE_PDA.bsod end, is_overclocked = function(o) return FE_PDA.overclocked end }
PDA.GetActiveSection = function(self) return FE_ON.tab end
xr_conditions = { surge_started = function() return FE_ON.surge end }
psi_storm_manager = { is_started = function() return FE_ON.psi end }
level.name = function() return FE_ON.level end
function get_actor_true_community() return FE_ON.community end
function fe_working()
    FE_PDA.sec, FE_PDA.upgrades, FE_PDA.bsod, FE_PDA.overclocked = "device_pda_2", {}, false, false
    FE_ON.charged, FE_ON.encrypted, FE_ON.tab, FE_ON.surge, FE_ON.psi = true, false, "eptArsenal", false, false
    FE_ON.level, FE_ON.community = "l01_escape", "stalker"
    fatal_error_mcm.REBOOT = 0
    fatal_error_mcm.SETTINGS = nil
    fe_guard(0)
end
"""

# DXML's xml object as modxml_arsenal uses it: a layout with or without a tab bar and a
# caption, the buttons it has; query answers the selectors the script asks, insertFromXMLString
# records what goes in (a button must go into the tab bar)
DXML = r"""
function make_xml(has_tab, has_caption, buttons)
    local x = { tab = has_tab and { buttons = {} } or nil, caption = has_caption, inserted = {}, dialogs = {} }
    for _, b in ipairs(buttons or {}) do x.tab.buttons[b] = true end
    function x:query(sel)
        if sel == "tab" then return self.tab and { self.tab } or {} end
        if sel == "caption_static" then return self.caption and { {} } or {} end
        local id = sel:match("^tab > button%[id=(.-)%]$")
        if id then return (self.tab and self.tab.buttons[id]) and { {} } or {} end
        local d = sel:match("^dialog%[id=(.-)%]$")
        if d then return self.dialogs[d] and { {} } or {} end
        if sel == "arsenal_spotted" then return self.spots and { {} } or {} end
        error("query: " .. sel)
    end
    function x:insertFromXMLString(s, parent)
        if s:find("^%s*<arsenal_spotted>") then
            self.spots = (self.spots or "") .. s
            return
        end
        if s:find("^%s*<dialog") then
            for d in s:gmatch('<dialog id="([%w_]+)"') do
                self.dialogs[d] = true
                self.inserted[#self.inserted + 1] = d
            end
            return
        end
        assert(parent == self.tab, "a button outside the tab bar")
        local id = s:match('id="([%w_]+)"')
        self.tab.buttons[id] = true
        self.inserted[#self.inserted + 1] = id
        LAST_BUTTONS = LAST_BUTTONS or {}
        LAST_BUTTONS[id] = s
    end
    return x
end
"""


def sizes():
    root = ET.fromstring(XML.split("?>", 1)[1])
    return {el.tag: [float(el.get(k, 0)) for k in ("x", "y", "width", "height")] for el in root}


def footer(g, ui, page_, src, check):
    """Silence and the credit line, as on the catalog; and nothing on the page reaches into the
    footer: the card (a gun's, over its attachment rows, and a suit's, which takes their room),
    the three rows the script places ATT_STEP apart, the tree, the kits and the details."""
    sil = page_.silence
    check(sil is not None and sil.checked is False and page_.credit.text == "Arsenal v1.2.1 by Windwalker",
          "the footer: Silence unticked while the messages are on, and the credit line: %s, %s"
          % (sil and sil.checked, page_.credit and page_.credit.text))
    if sil is not None:
        sil.checked = True               # the engine ticks the box, then calls back
        page_.cb.silence()
        check(g.NEWS_ON is False, "ticking Silence turns the messages off: %s" % g.NEWS_ON)
        sil.checked = False
        page_.cb.silence()
        check(g.NEWS_ON is True, "unticking it turns them on: %s" % g.NEWS_ON)
        g.NEWS_ON = False                # silenced in MCM: the next open shows it
        box = ui.get_ui().silence
        check(box.checked is True, "silenced in MCM, the box is ticked at the next open: %s" % box.checked)
        g.NEWS_ON = True
        box = ui.get_ui().silence
        check(box.checked is False, "and unticked once they are on again: %s" % box.checked)
    # the jailbreak lamp, as on the catalog: gone while it is off, lit in the warning color while
    # it is on, read afresh at every open
    lamp, lbl = page_.jailbreak, page_.jailbreak_lbl
    check(lamp is not None and lbl is not None and lamp.shown is False and lbl.shown is False,
          "the footer: no jailbreak lamp while the jailbreak is off: %s, %s"
          % (lamp and lamp.shown, lbl and lbl.shown))
    if lamp is not None and lbl is not None:
        warn = "warn"                    # the theme stub names the role
        g.JAILBREAK = True
        p = ui.get_ui()
        check(p.jailbreak.shown is True and p.jailbreak_lbl.shown is True and p.jailbreak.tcolor == warn
              and p.jailbreak_lbl.color == warn,
              "jailbroken in MCM, the next open lights the lamp and its label: %s %s %s %s"
              % (p.jailbreak.shown, p.jailbreak_lbl.shown, p.jailbreak.tcolor, p.jailbreak_lbl.color))
        g.JAILBREAK = False
        p = ui.get_ui()
        check(p.jailbreak.shown is False and p.jailbreak_lbl.shown is False,
              "and it goes out once the jailbreak is off: %s, %s" % (p.jailbreak.shown, p.jailbreak_lbl.shown))
    sz = sizes()
    rule = sz["rule_foot"][1]
    card_h, armor_h = (int(v) for v in re.search(r"local CARD_H, CARD_H_ARMOR = (\d+), (\d+)", src).groups())
    step = int(re.search(r"local ATT_STEP = (\d+)", src).group(1))
    bottom = {k: sz[k][1] + sz[k][3] for k in ("wb_list", "wb_tree_bg", "wb_tree", "wb_kits_lbl", "wb_kits_frame",
                                               "wb_kits_num", "wb_clear", "wb_info")}
    bottom["a suit's card"] = sz["wb_card"][1] + armor_h
    bottom["the last attachment row"] = sz["wb_att_btn"][1] + 2 * step + sz["wb_att_btn"][3]
    low = sorted((k, v) for k, v in bottom.items() if v > rule - 2)
    gun = sz["wb_card"][1] + card_h
    check(not low and gun <= sz["wb_att_lbl"][1] - 4,
          "the page stops above the footer's rule at %d, a gun's card (to %d) above its attachments (from %d): %s"
          % (rule, gun, sz["wb_att_lbl"][1], low))


def main():
    page, pages, modxml = PAGE, PAGES, MODXML
    mutant = sys.argv[1] if len(sys.argv) > 1 else None
    if mutant:
        old, new = MUTANTS[mutant]
        if mutant in PAGES_MUTANTS:
            assert pages.count(old) == 1, old
            pages = pages.replace(old, new)
        elif mutant in MODXML_MUTANTS:
            assert modxml.count(old) == 1, old
            modxml = modxml.replace(old, new)
        else:
            assert page.count(old) == 1, old
            page = page.replace(old, new)
    fails = []

    def check(cond, what):
        print(("ok    " if cond else "FAIL  ") + what)
        if not cond:
            fails.append(what)

    lua = L.LuaRuntime(unpack_returned_tuples=True)
    lua.execute(TW.STUBS, lua.table_from({k: lua.table_from(v) for k, v in TW.SECTIONS.items()}))
    lua.execute(WIDGETS, lua.table_from({k: lua.table_from(v) for k, v in sizes().items()}), lua.table_from(STRINGS))
    g = lua.globals()
    load = lua.eval("function(name, src) local env = setmetatable({}, {__index = _G}); local f = assert(loadstring(src)); "
                    "setfenv(f, env); _G[name] = env; f(); return env end")
    try:
        data = load("arsenal_workbench", DATA)
        data.on_game_start()
        ui = load("ui_arsenal_workbench", page)
    except L.LuaError as e:
        print("FAIL  the scripts load: %s" % e)
        print("\n1 failed")
        return 1
    # the catalog's page as far as the switch needs it
    lua.execute("""
ui_arsenal = { actions = {}, flat = nil }
function ui_arsenal.add_action(id, def) ui_arsenal.actions[id] = def end
function ui_arsenal.flat_window() return ui_arsenal.flat end
function ui_arsenal.open_flat() ui_arsenal.opened_flat = (ui_arsenal.opened_flat or 0) + 1 end
OPENED_PAGES = {}
PDA.SetActiveSubdialog = function(self, tab) OPENED_PAGES[#OPENED_PAGES + 1] = tab end
ui_arsenal_compare = { flat = nil }
function ui_arsenal_compare.get_ui() return "compare page" end
function ui_arsenal_compare.flat_window() return ui_arsenal_compare.flat end
function ui_arsenal_compare.open_flat() ui_arsenal_compare.opened_flat = (ui_arsenal_compare.opened_flat or 0) + 1 end
-- MAC's tile, for Back (arsenal_pages.back_to_launcher): there unless a case takes it away
TILE = true
z_arsenal_mac = { has_tile = function() return TILE end }
""")
    # the real arsenal_pages, for the page's Back; steps() loads it afresh for the switch and router
    try:
        load("arsenal_pages", pages)
    except L.LuaError as e:
        print("FAIL  arsenal_pages loads: %s" % e)
        print("\n1 failed")
        return 1
    lua.execute("""
GUN = item("wpn_test", 7, { "up_firsta_t", "up_secona_t" })
GUN.parent_obj = ACTOR_OBJ
-- what is on it, as game_object says: nothing
GUN.weapon_is_silencer = function() return false end
GUN.weapon_is_grenadelauncher = function() return false end
SUIT = item("suit_x", 3)
SUIT.parent_obj = ACTOR_OBJ
CARRIED = { SUIT, GUN, item("itm_basickit", 50), item("upgr_w_1_internal", 51), item("upgr_w_2_external", 52, nil, 2) }
STASHED = {}
BY_ID[7], BY_ID[3] = GUN, SUIT
WORLD = { [7] = "wpn_test", [3] = "suit_x" }
""")

    try:
        page_ = ui.get_ui()
    except L.LuaError as e:
        print("FAIL  the page builds: %s" % e)
        print("\n1 failed")
        return 1
    check(page_ is not None, "the page builds, every element in the layout")
    # the footer first: the steps below swap get_ui for the router's stand-in
    try:
        footer(g, ui, page_, page, check)
    except L.LuaError as e:
        check(False, "the footer runs: %s" % str(e).splitlines()[0])
    try:
        steps(lua, g, ui, data, page_, pages, modxml, load, check)
    except L.LuaError as e:
        check(False, "every step runs: %s" % str(e).splitlines()[0])
    print("\n%d failed" % len(fails))
    return 1 if fails else 0


def steps(lua, g, ui, data, page_, pages, modxml, load, check):

    def texts(item_list):
        return [(it.key, it.name.text, it.count and it.count.text) for it in item_list.values()]

    rows = texts(page_.list["items"])
    check(rows == [(None, "Carried", None), ("id:7", "test", None), ("id:3", "suit", None)],
          "the list: carried, guns before suits: %s" % rows)
    check(page_.cur.key == "id:7" and page_.title.text == "test" and page_.list.sel == 1,
          "the first item shown, its row selected: %s" % page_.cur.key)
    check(page_.page_workbench.active is True, "the switch shows this page pressed")

    def forms():
        return [f for f in page_.tree_view.content.values()]

    fs = forms()
    idx = [f.children[1].text for f in fs]
    check(idx == ["1", "2", "3", "4", "5"], "a form per row of the tree, numbered: %s" % idx)

    def slot(r, c):
        return page_.forms[r].slots[c]

    s11, s12, s21 = slot(1, 1), slot(1, 2), slot(2, 1)
    check(s11.pic.tex == "icon_up_firsta_t" and s11.mark.shown is True and s11.mark.tex == "ui_inGame2_workshop_upgr_green",
          "an installed upgrade: its picture, marked green")
    check(s12.mark.shown is True and s12.mark.tex == "ui_inGame2_workshop_upgr_dark" and "@110" in str(s12.pic.tcolor),
          "the other of its pair: shut, dark, dimmed")
    check(slot(1, 3).mark.shown is False and slot(2, 2).btn.shown is False, "an open upgrade unmarked; an empty place hidden")
    check((s21.pic.x, s21.pic.y) == (32, 26 + 25) and (slot(1, 1).pic.x, slot(1, 1).pic.y) == (32, 26)
          and (slot(1, 4).pic.x, slot(1, 4).pic.y) == (176, 76),
          "cells where the toolkit puts them, a lone one between its pair's places: %s" % ((s21.pic.x, s21.pic.y),))
    check(s11.num.text == "1" and s11.num.color == "good" and slot(1, 3).num.text == "2"
          and slot(1, 5).num.text == "0" and slot(1, 5).num.color == "danger",
          "each cell's kit with how many are held, red at none: %s %s %s" % (s11.num.text, slot(1, 3).num.text, slot(1, 5).num.text))

    def card_rows():
        """(name, now, arrow, planned, planned's color) a row"""
        box = page_.card.content[1] if page_.card.content and len(page_.card.content) else None
        rows, cur = [], None
        for c in (box.children.values() if box else []):
            if c.path == "wb_card_name":
                cur = [c.text, None, None, None, None]
                rows.append(cur)
            elif c.path == "wb_card_now" and cur:
                cur[1] = c.text
            elif c.path == "wb_card_to" and cur:
                cur[2] = c.text
            elif c.path == "wb_card_plan" and cur:
                cur[3], cur[4] = c.text, c.color
        return [tuple(r) for r in rows]

    ct = card_rows()
    check(ct[:2] == [("ui_inv_accuracy", None, None, "72 perc", None), ("ui_inv_rate_of_fire", None, None, "600 rpm", None)],
          "the card now: a value the plan leaves alone in the last column; names without the game's color codes: %s"
          % ct[:2])

    # the tree scrolled down to its fifth row stays there through a click on it (Clear scrolls a
    # view to its top), at the next update, as far as it still reaches; the item shown anew starts
    # at its top
    tv = page_.tree_view
    tv.scroll_pos = 900
    page_.cb["wb_cell_5_1"]()
    page_.Update(page_)
    clamped = tv.scroll_pos
    page_.cb["wb_cell_5_1"]()
    page_.Update(page_)
    kept = tv.scroll_pos
    page_ = ui.get_ui()
    page_.Update(page_)
    anew = tv.scroll_pos
    check(clamped == 228 and kept == 228 and anew == 0 and len(data.plan_of(7, "wpn_test")[0]) == 0,
          "a click on a lower row keeps the tree scrolled there, as far as it reaches; shown anew, at its top: "
          "%s %s %s" % (clamped, kept, anew))
    # GetMaxScrollPos as a script read it in game, 1, while the tree scrolled: the position goes
    # back all the same
    tv.max_read = 1
    tv.scroll_pos = 200
    page_.cb["wb_cell_5_1"]()
    page_.Update(page_)
    stale = tv.scroll_pos
    page_.cb["wb_cell_5_1"]()
    page_.Update(page_)
    tv.max_read = None
    check(stale == 200 and len(data.plan_of(7, "wpn_test")[0]) == 0,
          "a GetMaxScrollPos read of 1 does not hold the tree at its top: %s" % stale)

    # a click plans: the row, the card, the kits follow
    page_.cb["wb_cell_1_5"]()
    plan = data.plan_of(7, "wpn_test")[0]
    check(sorted(plan.keys()) == ["up_firstc_t", "up_firste_t"], "a click plans it and what it needs: %s" % sorted(plan.keys()))
    check(page_.rows["id:7"].count.text == "+2", "the list counts the plan: %s" % page_.rows["id:7"].count.text)
    ct = card_rows()
    check(len(ct) > 1 and ct[0] == ("ui_inv_accuracy", "72 perc", STRINGS["st_arsenal_wb_to"], "74 perc", "good"),
          "the card: now, the arrow, then planned, green when better: %s" % ct[:1])
    check(any(r[4] == "danger" for r in ct) and ct[1][1] is None, "worse planned values red; an unchanged one alone: %s" % ct)
    kits = [(c.num.text, c.num.color) for c in page_.kit_cells.values() if c.num.shown]
    check(kits == [("1/2", "good"), ("1/0", "danger")], "the kits the plan takes, needed/held: %s" % kits)
    check(slot(1, 3).mark.tex == "ui_inGame2_workshop_upgr_yellow", "planned: yellow")
    check(page_.btn_clear.enabled is True and page_.btn_install.enabled is True,
          "a plan and a toolkit: Clear and Install: %s %s %s" % (page_.btn_clear.enabled, page_.btn_install.enabled,
                                                               page_.install_why))
    page_.cb["wb_cell_1_3"]()
    check(len(data.plan_of(7, "wpn_test")[0]) == 0, "a click on a planned one takes it out, and what only it opened")

    # a click refused: the reason in the details
    page_.cb["wb_cell_1_2"]()
    info = [c.text for c in page_.info.content[1].children.values()]
    check(len(data.plan_of(7, "wpn_test")[0]) == 0 and "name_up_firstb_t" in info[0] and "Not with" in info[1],
          "a click it cannot take: nothing planned, the details say why: %s" % info[:2])

    # the details follow the cursor; its lines are asked for with the carried item's id
    lua.execute("function record(d) local f = d.effects; d.effects = function(cell, id) FX_ID = id; return f(cell, id) end end")
    g.record(data)
    g.HOVER = slot(1, 3).btn
    page_.Update(page_)
    check(g.FX_ID == 7, "an upgrade's lines are for the carried item: %s" % g.FX_ID)
    info = [c.text for c in page_.info.content[1].children.values()]
    check(len(info) >= 4 and info[0] == "name_up_firstc_t" and info[1] == "Click to plan it."
          and info[2].startswith("Kit: kit_2_external") and "line prop_dispersion of s_firstc" in info,
          "the upgrade under the cursor: name, state, kit, its lines: %s" % info)
    # the cursor resting there: frame after frame, nothing made for the collector (GC profilers
    # rank scripts by what they leave), the collector stopped and the JIT off
    per_frame = lua.eval("""function(page, frames)
        if jit then jit.off() end
        page.Update(page)
        collectgarbage("collect"); collectgarbage("stop")
        local before = collectgarbage("count")
        for _ = 1, frames do page.Update(page) end
        local kb = collectgarbage("count") - before
        collectgarbage("restart")
        if jit then jit.on() end
        return kb * 1024 / frames
    end""")(page_, 500)
    check(per_frame < 4, "the cursor resting on an upgrade: no table a frame: %.1f bytes a frame" % per_frame)

    def info_now():
        return [c.text for c in page_.info.content[1].children.values()]
    # off it, its details stay a moment, and as long as the cursor is on the details panel (its
    # scrollbar is the panel's), so what it does below its description can be scrolled to; then
    # the plan
    g.HOVER = None
    page_.Update(page_)
    stay = info_now()[:1]
    g.HOVER = page_.info
    g.NOW = g.NOW + 5000
    page_.Update(page_)
    on_panel = info_now()[:1]
    g.HOVER = None
    page_.Update(page_)
    off_panel = info_now()[:1]
    g.NOW = g.NOW + 1600
    page_.Update(page_)
    info = info_now()
    check(stay == ["name_up_firstc_t"] and on_panel == ["name_up_firstc_t"] and off_panel == ["name_up_firstc_t"],
          "the details stay a moment off the upgrade, and while the cursor is on them: %s %s %s"
          % (stay, on_panel, off_panel))
    check(info and info[0].startswith("Click upgrades"), "away from the tree and the details: the plan: %s" % info[:1])
    # the page drawn anew while the details still stay (Clear, a moment off the upgrade): back on
    # the upgrade, its details again
    g.HOVER = slot(1, 3).btn
    page_.Update(page_)
    g.HOVER = None
    page_.Update(page_)
    page_.cb.wb_clear()
    g.HOVER = slot(1, 3).btn
    page_.Update(page_)
    back = info_now()[:1]
    g.HOVER = None
    g.NOW = g.NOW + 1600
    page_.Update(page_)
    check(back == ["name_up_firstc_t"], "redrawn, then back on the upgrade: its details: %s" % back)

    # what keeps an upgrade shut: its row's openers, " or " spaced (the string table trims the
    # text's own spaces); one of them in, the other row's group
    g.HOVER = slot(1, 5).btn
    page_.Update(page_)
    info15 = info_now()
    page_.cb["wb_cell_4_1"]()
    g.HOVER = slot(4, 3).btn
    page_.Update(page_)
    info43 = info_now()
    page_.cb["wb_cell_4_1"]()
    g.HOVER = None
    check(len(info15) > 1 and info15[1] == "Needs name_up_firstc_t or name_up_firstd_t first. Click to plan both.",
          "both openers named, \" or \" between them: %s" % info15[1:2])
    check(len(info43) > 1 and info43[1] == STRINGS["st_arsenal_wb_state_group"],
          "its row's opener planned, the other row's group needed: %s" % info43[1:2])

    # a second visit: marked red, told
    page_.cb["wb_cell_4_3"]()
    check(slot(4, 3).mark.tex == "ui_inGame2_workshop_upgr_red" and slot(5, 3).mark.tex == "ui_inGame2_workshop_upgr_yellow",
          "the upgrade for a second visit red, the rest yellow")
    info = [c.text for c in page_.info.content[1].children.values()]
    check(any("second visit" in x for x in info), "and the details say so: %s" % info)

    # attachments: a gun shows them, cycling through what fits
    att = [(r.lbl.shown, r.btn.shown, r.btn.text) for r in page_.att_rows.values()]
    check(att[0][1] is False and att[2][1] is True and att[2][2] == "None", "a gun: the launcher the plan mounts: %s" % att)
    page_.cb["wb_att_3"]()
    check(data.plan_of(7, "wpn_test")[1].launcher == "gl_up" and page_.att_rows[3].btn.text == "gl_up",
          "a click attaches it to the plan: %s" % page_.att_rows[3].btn.text)
    page_.cb["wb_att_3"]()
    check(data.plan_of(7, "wpn_test")[1].launcher is None, "and off again")
    # the upgrade that mounts it unplanned, a launcher planned on it leaves the plan: its weight off
    # the card, its row gone
    page_.cb["wb_att_3"]()
    page_.cb["wb_cell_5_1"]()
    weight = card_rows()[-1]
    check(data.plan_of(7, "wpn_test")[1].launcher is None and page_.att_rows[3].btn.shown is False
          and weight[3] == "3.3 kg",
          "its mount unplanned, a planned launcher leaves the plan and the card: %s %s"
          % (data.plan_of(7, "wpn_test")[1].launcher, weight))

    # Clear
    page_.cb.wb_clear()
    check(len(data.plan_of(7, "wpn_test")[0]) == 0 and page_.rows["id:7"].count.text == "", "Clear empties the plan")
    check(page_.btn_install.enabled is False, "nothing planned: no Install")
    # a plan saved with a launcher and no mount for it (as 1.8.5 could leave one): dropped when
    # shown, and saved so
    data.set_plan(7, "wpn_test", lua.eval("{}"), lua.eval("{ launcher = 'gl_up' }"))
    ui.show_next(None, 7)
    page_ = ui.get_ui()
    check(data.plan_of(7, "wpn_test")[1].launcher is None and page_.btn_clear.enabled is False,
          "a saved launcher without its mount: gone when shown, nothing left to clear: %s"
          % data.plan_of(7, "wpn_test")[1].launcher)

    # Install: the toolkit's handoff, only when it can go
    lua.execute("INSTALLS = {}; arsenal_workbench.install = function(id, sec, plan) INSTALLS[#INSTALLS + 1] = { id = id, sec = sec } end")
    page_.cb.wb_install()
    check(len(g.INSTALLS) == 0, "Install with nothing planned does nothing")
    page_.cb["wb_cell_1_3"]()
    page_.cb.wb_install()
    check(len(g.INSTALLS) == 1 and g.INSTALLS[1].id == 7, "Install hands the item to the toolkit")

    # a carried gun with its suppressor and launcher on (game_object's weapon_is_silencer and
    # weapon_is_grenadelauncher): both shown as they are, their weight in the card's
    lua.execute("""
SEC.wpn_both = { upgrades = "up_gr_thirda_t", silencer_status = "2", silencer_name = "sil_own",
    grenade_launcher_status = "2", grenade_launcher_name = "gl_up", inv_name = "st_both", inv_weight = "3" }
CATS.wpn_both = "rifles"
BOTH = item("wpn_both", 9)
BOTH.parent_obj = ACTOR_OBJ
BOTH.weapon_is_silencer = function() return true end
BOTH.weapon_is_grenadelauncher = function() return true end
table.insert(CARRIED, BOTH)
BY_ID[9], WORLD[9] = BOTH, "wpn_both"
""")
    ui.show_next(None, 9)
    page_ = ui.get_ui()
    now = page_.att_now
    att = [(r.btn.shown, r.btn.text) for r in page_.att_rows.values()]
    weight = card_rows()[-1]
    check(page_.cur.key == "id:9" and now.silencer == "sil_own" and now.launcher == "gl_up"
          and att[1:] == [(True, "sil_own"), (True, "gl_up")],
          "a gun with its suppressor and launcher on: both shown as they are: %s %s" % (dict(now.items()), att))
    check(weight[3] == "4.6 kg", "and their weight is in the gun's, 3 + 0.3 + 1.3: %s" % (weight,))
    lua.execute("table.remove(CARRIED); BY_ID[9], WORLD[9] = nil, nil")

    # more kinds of kit than frames: the last frame counts the rest
    data.set_plan(7, "wpn_test", lua.eval("""{ up_firstc_t = true, up_firstf_t = true, up_seconc_t = true, up_secone_t = true,
        up_thirda_t = true, up_fourta_t = true, up_fourtd_t = true, up_fourte_t = true, up_fiftha_t = true,
        up_fifthd_t = true }"""), None)
    ui.show_next(None, 7)
    page_ = ui.get_ui()
    shown = [c.num.text for c in page_.kit_cells.values() if c.back.shown]
    check(len(shown) == 6 and shown[5] == "+2" and len(page_.kits) == 7,
          "seven kinds of kit: five shown, the last frame counts two more: %s" % shown)
    data.set_plan(7, "wpn_test", lua.eval("{ up_firstc_t = true }"), None)

    # the suit: no attachments, its own card
    page_.list.sel = 2
    page_.cb.wb_list()
    check(page_.cur.key == "id:3" and all(r.btn.shown is False for r in page_.att_rows.values()), "a suit: no attachments")
    page_.list.sel = 0
    page_.cb.wb_list()
    check(page_.cur.key == "id:3" and page_.list.sel == 2, "a heading picks nothing: %s %s" % (page_.cur.key, page_.list.sel))

    # Customize: a model from the catalog, under its heading; one carried, that one
    ui.show_next("wpn_own")
    page_ = ui.get_ui()
    rows = texts(page_.list["items"])
    check(rows[-2:] == [(None, "From the catalog", None), ("sec:wpn_own", "own", None)] and page_.cur.key == "sec:wpn_own",
          "a model from the catalog: under its heading, shown: %s" % rows)
    check(page_.btn_install.enabled is False, "a model is planned only")
    check(rows[1] == ("id:7", "test", "+1"), "the list counts each item's plan as it fills: %s" % (rows[1],))
    # a scope: each that fits, then as it is (none now)
    seen, labels = [], []
    lua.execute("SEC.scope_a.inv_name = 'Scope A (rail)'; SEC.scope_b.inv_name = 'Scope B w/ red dot'")
    for _ in range(3):
        page_.cb["wb_att_1"]()
        seen.append(data.plan_of(None, "wpn_own")[1].scope)
        labels.append(page_.att_rows[1].btn.text)
    check(seen == ["scope_a", "scope_b", None], "the scope steps through what fits, then back: %s" % seen)
    check(labels == ["Scope A", "Scope B", "None"], "long names shortened on their buttons: %s" % labels)
    # a gun carried before the one asked for: the one asked for is picked, not the first
    lua.execute("OWN = item('wpn_own', 4); OWN.parent_obj = ACTOR_OBJ; table.insert(CARRIED, OWN); BY_ID[4] = OWN; WORLD[4] = 'wpn_own'")
    ui.show_next("wpn_test")
    page_ = ui.get_ui()
    check(page_.cur.key == "id:7" and page_.entries[1].key == "id:4",
          "a model the player carries: the carried one: %s" % page_.cur.key)
    page_.list.sel = 3
    page_.cb.wb_list()
    page_ = ui.get_ui()
    check(page_.cur.key == "id:3", "asked once: the next opening keeps the item picked since: %s" % page_.cur.key)
    # a plan made stale (the item has since got one of its upgrades): checked when shown, and kept so
    data.set_plan(7, "wpn_test", lua.eval("{ up_firsta_t = true, up_firstc_t = true }"), None)
    ui.show_next(None, 7)
    page_ = ui.get_ui()
    check(sorted(data.plan_of(7, "wpn_test")[0].keys()) == ["up_firstc_t"],
          "an item's plan is checked against it when shown: %s" % sorted(data.plan_of(7, "wpn_test")[0].keys()))

    # what the last handoff left unchecked: told on that item only, but what it has got since
    lua.execute("""
TWIN = item("wpn_test", 8, { "up_firsta_t" })
TWIN.parent_obj = ACTOR_OBJ
table.insert(CARRIED, TWIN)
BY_ID[8], WORLD[8] = TWIN, "wpn_test"
""")
    data.last_install = lua.eval("{ id = 7, sec = 'wpn_test', left = { 'up_firstc_t', 'up_firsta_t' } }")

    def left_line(id_):
        ui.show_next(None, id_)
        p = ui.get_ui()
        return [c.text for c in p.info.content[1].children.values() if c.text.startswith("Left unchecked")]
    left7, left8 = left_line(7), left_line(8)
    lua.execute("table.remove(CARRIED); BY_ID[8], WORLD[8] = nil, nil")
    data.last_install = None
    check(left7 == ["Left unchecked last time: up_firstc_t."] and left8 == [],
          "what the handoff left: on that item, without what it has since; not on another of its model: %s %s"
          % (left7, left8))

    # a scope put on the gun shown makes it anew under another id (_g.alife_clone_weapon): the page
    # follows it
    lua.execute("""
TMP = item("wpn_test", 60, {})
TMP.parent_obj = ACTOR_OBJ
table.insert(CARRIED, TMP)
BY_ID[60], WORLD[60] = TMP, "wpn_test"
""")
    ui.show_next(None, 60)
    shown = ui.get_ui().cur.key
    new = lua.eval("function() return alife_clone_weapon(se_item(60, 'wpn_test'), 'wpn_test').id end")()
    lua.execute("TMP.idv = %d; BY_ID[60], WORLD[60] = nil, nil; BY_ID[%d], WORLD[%d] = TMP, 'wpn_test'" % (new, new, new))
    followed = ui.get_ui().cur.key
    lua.execute("table.remove(CARRIED); BY_ID[%d], WORLD[%d] = nil, nil" % (new, new))
    check(shown == "id:60" and followed == "id:%d" % new,
          "the gun shown, made anew under another id, still shown: %s %s" % (shown, followed))

    # the switch, Back
    lua.execute("REAL_OPEN = arsenal_pages.open; arsenal_pages.open = function(p) LAST_OPEN = p end")
    page_.cb.page_catalog()
    check(g.LAST_OPEN == "catalog", "the switch opens the catalog")
    page_.cb.page_compare()
    check(g.LAST_OPEN == "compare", "and Compare")
    page_.cb.btn_back()
    check(g.OPENED_PAGES[len(g.OPENED_PAGES)] == "eptLauncher", "Back goes to the launcher")
    lua.execute("arsenal_pages.open = REAL_OPEN")
    # with a PDA tab of the catalog's own instead of MAC's tile: no Back in the PDA, Install in its
    # place; flat, Back stays
    sz = sizes()
    back_end = sz["btn_back"][0] + sz["btn_back"][2]
    inst_x, inst_w = sz["wb_install"][0], sz["wb_install"][2]
    g.TILE = False
    page_ = ui.get_ui()
    untiled = (page_.btn_back.shown, page_.btn_install.x)
    g.TILE = True
    page_ = ui.get_ui()
    tiled = (page_.btn_back.shown, page_.btn_install.x)
    check(untiled == (False, back_end - inst_w) and tiled == (True, inst_x),
          "without MAC's tile, no Back and Install in its place; with it, as laid out: %s %s" % (untiled, tiled))
    callbacks = page_.ncb
    check(max(callbacks.values()) == 1, "each callback registered once, however often the page fills: %s" % max(callbacks.values()))

    # arsenal_pages: the switch and the router
    lua.execute("arsenal_pages = nil")
    try:
        pg = load("arsenal_pages", pages)
        pg.on_game_start()
    except L.LuaError as e:
        check(False, "arsenal_pages loads: %s" % e)
        return
    act = g.ui_arsenal.actions.workbench
    check(act is not None and act.label == "st_arsenal_wb_customize" and act.show("wpn_own") is True
          and act.show("wpn_plain") is False, "Customize on the catalog's pages that Workbench can plan for")
    # the catalog refusing it: caught (the game starts every script in one pass, and an error would
    # stop the rest), one line
    lua.execute("REAL_ADD = ui_arsenal.add_action; ui_arsenal.add_action = function() error('no catalog') end")
    n, err = len(g.logs), None
    try:
        pg.on_game_start()
    except L.LuaError as e:
        err = str(e).splitlines()[0]
    lua.execute("ui_arsenal.add_action = REAL_ADD")
    check(err is None and len(g.logs) == n + 1 and "no catalog" in g.logs[n + 1],
          "the catalog refusing Customize: caught, one line: %s %s" % (err, list(g.logs.values())[n:]))
    lua.execute("""
ORIG_CALLS = {}
pda = { set_active_subdialog = function(section, a, b) ORIG_CALLS[#ORIG_CALLS + 1] = { section, a, b }; return "other page" end }
""")
    g.callbacks.on_game_load()
    first = g.pda.set_active_subdialog
    g.callbacks.on_game_load()
    check(lua.eval("function(a, b) return a == b end")(first, g.pda.set_active_subdialog), "wrapped once")
    r = g.pda.set_active_subdialog("eptWorkbench")
    check(r is not None and r.list is not None and r.forms is not None, "the router: Workbench's section is its page")
    r = g.pda.set_active_subdialog("eptArsenalCompare")
    check(r == "compare page", "and Compare's section is its page: %s" % (r,))
    r = g.pda.set_active_subdialog("eptTasks", 1, 2)
    calls = [list(c.values()) for c in g.ORIG_CALLS.values()]
    check(r == "other page" and calls == [["eptTasks", 1, 2]], "any other section passes down whole, once: %s" % calls)
    lua.execute("ui_arsenal_workbench.get_ui = function() error('boom') end; "
                "ui_arsenal_compare.get_ui = function() error('boom') end")
    n = len(g.logs)
    r = g.pda.set_active_subdialog("eptWorkbench")
    r2 = g.pda.set_active_subdialog("eptArsenalCompare")
    check(r is None and r2 is None and len(g.logs) == n + 2, "a page that fails: nothing, logged")
    lua.execute("PDA.shown = true; OPENED_PAGES = {}")
    lua.execute("ui_arsenal_workbench.get_ui = function() return 'page' end")
    act.run("wpn_own")
    check(list(g.OPENED_PAGES.values()) == ["eptWorkbench"], "Customize opens Workbench's section")
    lua.execute("NEXT = nil; ui_arsenal_workbench.show_next = function(sec, id) NEXT = sec end")
    act.run("wpn_own")
    check(g.NEXT == "wpn_own", "on that model")
    lua.execute("ui_arsenal.flat = { Close = function() CLOSED = true end }; FLAT_WB = 0; "
                "ui_arsenal_workbench.open_flat = function() FLAT_WB = FLAT_WB + 1 end")
    pg.open("workbench", "wpn_own")
    check(g.CLOSED is True and g.FLAT_WB == 1, "in the flat window: the catalog's closes, Workbench's opens")
    lua.execute("CLOSED = nil; ui_arsenal.flat = nil; ui_arsenal.opened_flat = 0; "
                "ui_arsenal_compare.flat = { Close = function() CMP_CLOSED = true end }")
    pg.open("catalog")
    check(g.CMP_CLOSED is True and g.ui_arsenal.opened_flat == 1, "Compare's window closes for the catalog's")
    lua.execute("ui_arsenal_compare.flat = nil; ui_arsenal.flat = { Close = function() CLOSED = true end }")
    pg.open("compare")
    check(g.CLOSED is True and g.ui_arsenal_compare.opened_flat == 1 and g.ui_arsenal.opened_flat == 1,
          "and the catalog's for Compare's")
    lua.execute("ui_arsenal.flat = nil")

    # Fatal Error: the flat window opens only when the PDA would show the page
    check(pg.pda_works() is True, "without Fatal Error, the PDA is no condition")
    lua.execute(FE)
    cases = [("", True, "a working PDA"),
             ("FE_PDA.sec = nil", False, "no PDA in its slot"),
             ("FE_PDA.sec = 'itm_pda_common'", False, "an NPC's PDA in the slot"),
             ("FE_ON.charged = false", False, "a dead or broken PDA"),
             ("FE_ON.encrypted = true", False, "an encrypted PDA"),
             ("fatal_error_mcm.REBOOT = 5", False, "rebooting"),
             ("FE_ON.tab = 'eptBios'", False, "in its BIOS"),
             ("FE_PDA.bsod = true", False, "crashed"),
             ("FE_ON.surge = true", False, "an emission"),
             ("FE_ON.psi = true", False, "a psi storm"),
             ("FE_ON.surge = true; fe_guard(30)", True, "an emission just after a reboot"),
             ("FE_ON.psi = true; FE_PDA.overclocked = true", True, "a psi storm, overclocked"),
             ("FE_ON.level = 'l12u_sarcofag'", False, "the Sarcophagus"),
             ("FE_ON.level = 'l12u_sarcofag'; FE_PDA.overclocked = true", True, "the Sarcophagus, overclocked"),
             ("FE_ON.level = 'l10_radar'", False, "a level the Monolith jams"),
             ("FE_ON.level = 'l10_radar'; FE_PDA.upgrades.up_seconc_pda = true", True, "there, with the upgrade against it"),
             ("FE_ON.level = 'l10_radar'; FE_ON.community = 'monolith'", True, "there, as the Monolith"),
             ("FE_ON.level = 'l10_radar'; FE_PDA.overclocked = true", True, "there, overclocked"),
             # 1.7.9.5's switches for the two, on as it ships
             ("FE_ON.level = 'l12u_sarcofag'; fatal_error_mcm.SETTINGS = { locs = { secret_errors = false } }",
              True, "the Sarcophagus, its errors switched off"),
             ("FE_ON.level = 'l12u_sarcofag'; fatal_error_mcm.SETTINGS = { locs = { secret_errors = true } }",
              False, "the Sarcophagus, its errors on"),
             ("FE_ON.level = 'l10_radar'; fatal_error_mcm.SETTINGS = { locs = { monolith_hackers = false } }",
              True, "a jammed level, the jam switched off"),
             ("FE_ON.level = 'l10_radar'; fatal_error_mcm.SETTINGS = { locs = { monolith_hackers = true } }",
              False, "a jammed level, the jam on")]
    bad = []
    for setup, want, what in cases:
        lua.execute("fe_working(); " + setup)
        got = pg.pda_works()
        if got is not want:
            bad.append((what, got))
    check(not bad, "with Fatal Error, the flat window only when its PDA would show the page, in %d cases: %s"
          % (len(cases), bad))
    # an unlocalizer (Modded Exes) makes the reboot guard a field of Fatal Error's script: read there
    lua.execute("fe_working(); FE_ON.surge = true; FE_CALL = fatal_error_mcm.process_pda_call\n"
                "fatal_error_mcm.reboot_protection = 30\n"
                "fatal_error_mcm.process_pda_call = function() return fatal_error_mcm.reboot_protection end")
    unloc = pg.pda_works()
    lua.execute("fatal_error_mcm.process_pda_call, fatal_error_mcm.reboot_protection = FE_CALL, nil")
    check(unloc is True, "an emission just after a reboot, the guard a field an unlocalizer made of it: %s" % unloc)
    lua.execute("fe_working(); fe_utils.is_bsod = function() error('changed') end")
    n = len(g.logs)
    first, second = pg.pda_works(), pg.pda_works()
    check(first is True and second is True and len(g.logs) == n + 1,
          "Fatal Error's state unreadable: it opens anyway, logged once: %s %s %d" % (first, second, len(g.logs) - n))
    lua.execute("fatal_error_mcm, fe_utils = nil, nil")

    # modxml_arsenal: the tab buttons, in every PDA layout with a tab bar and a caption
    lua.execute(DXML)
    try:
        mx = load("modxml_arsenal", modxml)
        mx.on_xml_read()
    except L.LuaError as e:
        check(False, "modxml_arsenal loads: %s" % e)
        return
    read = g.callbacks.on_xml_read

    def inserted(name, tab=True, caption=True, have=()):
        x = g.make_xml(tab, caption, lua.table_from(list(have)))
        read(name, x)
        return sorted(x.inserted.values())
    both = ["eptArsenal", "eptArsenalCompare", "eptWorkbench"]
    layouts = ["ui\\pda.xml", "ui\\pda_16.xml", "ui/pda_16.xml", "ui\\pda_zero.xml", "ui\\pda_zero_16.xml",
               "ui\\pda_one_16.xml", "ui\\pda_two_16.xml"]
    missed = [n for n in layouts if inserted(n) != both]
    check(not missed, "the three buttons in the PDA's layouts and Fatal Error's per-model ones: %s" % missed)
    # parked: no width, and a see-through caption in every state, so a bar laid out by other code
    # draws nothing of it; the text stays, for the PDA's title
    parked = {}
    for bid, s in g.LAST_BUTTONS.items():
        b = ET.fromstring(s)
        tc = b.find("text_color")
        parked[bid] = (b.get("width"), b.find("text").text,
                       tc is not None and all(tc.find(k) is not None and tc.find(k).get("a") == "0" for k in "etdh"))
    check(parked == {"eptArsenal": ("0", "st_arsenal_title", True),
                     "eptWorkbench": ("0", "st_arsenal_workbench", True),
                     "eptArsenalCompare": ("0", "st_arsenal_compare", True)},
          "each parked button: no width, its title, a see-through caption: %s" % parked)
    others = [("ui\\pda_apps_16.xml", False, False), ("ui\\pda_bios_16.xml", False, False),
              ("ui\\pda_glitched.xml", False, False), ("ui\\pda_widget.xml", True, False),
              ("ui\\inventory_new.xml", True, True), ("ui\\pda_16.xml.bak", True, True)]
    wrong = [(n, inserted(n, t, c)) for n, t, c in others if inserted(n, t, c)]
    check(not wrong, "none where there is no tab bar and caption, or in another file: %s" % wrong)
    check(inserted("ui\\pda_16.xml", have=("eptArsenal",)) == ["eptArsenalCompare", "eptWorkbench"],
          "a button already there, not twice")
    x = g.make_xml(False, False)
    read("gameplay\\dialogs.xml", x)
    read("gameplay\\dialogs.xml", x)
    check(sorted(x.inserted.values()) == ["arsenal_gunsmith", "arsenal_rumor"], "the talks go into the dialogs once: %s"
          % sorted(x.inserted.values()))
    # the map marker's spot type (arsenal_map), once in each map_spots file the game may read: the
    # type arsenal_map adds, whose spot is there under the name it gives, with a texture Arsenal has
    got = {}
    for name in ("ui\\map_spots.xml", "ui\\map_spots_16.xml", "ui/map_spots_21.xml", "ui\\map_spots_relations.xml", "ui\\pda_16.xml"):
        x = g.make_xml(False, False)
        read(name, x)
        read(name, x)
        got[name] = x.spots
    spots = [v for v in got.values() if v]
    check([k for k, v in got.items() if v] == ["ui\\map_spots.xml", "ui\\map_spots_16.xml", "ui/map_spots_21.xml"]
          and len(set(spots)) == 1, "the marker's spot type goes into the map_spots files: %s" % sorted(got))
    root = ET.fromstring("<w>%s</w>" % spots[0])
    kind = re.search(r'(?m)^SPOT = "(\w+)"', io.open(os.path.join(GD, "scripts", "arsenal_map.script"), encoding="latin-1").read()).group(1)
    shows = root.find(kind + "/level_map").get("spot") if len(root) == 2 else None
    tex = root.find(shows + "/texture").text if shows and root.find(shows) is not None else None
    atlas = io.open(os.path.join(GD, "configs", "ui", "textures_descr", "ui_arsenal.xml"), encoding="cp1251").read()
    check(len(root) == 2 and root.find(kind + "/mini_map") is None and 'id="%s"' % tex in atlas,
          "once each: %s, on the PDA's map only, shown by %s with %s" % (kind, shows, tex))

    # an edit that fails is caught (DXML calls every mod's in turn, unguarded: an error would skip
    # the rest) and logged once
    lua.execute("function BAD_XML(x) x.query = function() error('broken layout') end; return x end")
    n, errs = len(g.logs), []
    for name in ("ui\\pda_16.xml", "ui\\pda.xml"):
        try:
            read(name, g.BAD_XML(g.make_xml(True, True)))
        except L.LuaError as e:
            errs.append(str(e).splitlines()[0])
    check(not errs and len(g.logs) == n + 1 and "broken layout" in g.logs[n + 1],
          "an edit that fails: caught, so DXML goes on to the other mods', and logged once: %s %s"
          % (errs, list(g.logs.values())[n:]))

    # the talks on each character's list: the rumor on anyone's, the gunsmith's on a technician's or
    # trader's; each once; a list that fails, caught and logged
    mx.on_game_start()
    talks = g.callbacks.on_specific_character_dialog_list
    lua.execute("""function DLIST(have)
        local l = { d = {}, n = 0 }
        for _, x in ipairs(have) do l.d[x] = true end
        function l:has(x) return self.d[x] == true end
        function l:add(x) self.d[x] = true; self.n = self.n + 1 end
        return l
    end""")
    plain, smith, trader = (g.DLIST(lua.table_from(h)) for h in ([], ["dm_tech_repair"], ["dm_init_trader"]))
    try:
        talks(1, plain)
        talks(2, smith)
        talks(2, smith)
        talks(3, trader)
        err = None
    except L.LuaError as e:
        err = str(e).splitlines()[0]
    check(err is None and plain.d.arsenal_rumor is True and plain.d.arsenal_gunsmith is None and plain.n == 1
          and smith.d.arsenal_gunsmith is True and smith.n == 2 and trader.d.arsenal_gunsmith is True,
          "the talks: the rumor on anyone's list, the gunsmith's on a technician's or trader's, once: %s %s %s"
          % (err, plain.n, smith.n))
    n, err = len(g.logs), None
    try:
        talks(4, lua.eval("{ has = function() error('no list') end }"))
    except L.LuaError as e:
        err = str(e).splitlines()[0]
    check(err is None and len(g.logs) == n + 1 and "no list" in g.logs[n + 1],
          "a list that fails: caught and logged: %s %s" % (err, list(g.logs.values())[n:]))

    ownership(lua, g, check)


def ownership(lua, g, check):
    """The tree's rows are its scroll view's from the start and stay its own through every fill,
    so they go with the page (made without a parent, five rows of 37 windows were never freed, a
    page a load). The item's rows open in order, the rest folded away below them; a row is never
    used once freed. Pages made here apart from the one the PDA shows."""
    rows_of = lua.eval("""function(sec)
        local t, out = arsenal_workbench.tree(sec), {}
        for r = 1, arsenal_workbench.ROWS do if t and t[r] and next(t[r]) then out[#out + 1] = r end end
        return out end""")
    new_page = lua.eval("function() return WorkbenchPDA() end")

    def layout(p):
        return [(int(f.children[1].text), f.shown, int(f.h)) for f in p.tree_view.content.values()]

    def want(rows):
        return [(r, True, 120) for r in rows] + [(r, False, 0) for r in range(1, 6) if r not in rows]

    def left(p):
        """the rows, and the windows in them, the page took nothing of with it"""
        out = []
        for f in p.forms.values():
            out += [w.path for w in [f.st] + list(f.st.children.values()) if not w.freed]
        return out

    def pick(p, key):
        keys = [it.key for it in p.list["items"].values()]
        p.list.sel = keys.index(key)
        p.cb.wb_list()

    try:
        p0 = new_page()
        g.free(p0)
        check(not left(p0), "a page gone before it fills takes its tree's rows with it: %s" % left(p0)[:3])

        gun, suit = list(rows_of("wpn_test").values()), list(rows_of("suit_x").values())
        p1 = new_page()
        p1.Reset(p1, None)
        pick(p1, "id:7")
        a = layout(p1)
        pick(p1, "id:3")
        b = layout(p1)
        pick(p1, "id:7")
        c = layout(p1)
        check(suit == [3] and a == want(gun) and c == a, "a gun's rows open in order: %s" % a)
        check(b == want(suit), "a suit with only its third row: that row open, the others folded away below: %s" % b)
        pick(p1, "id:3")
        g.free(p1)
        check(not left(p1), "refilled and gone with rows folded: every row and window in it freed, once: %s" % left(p1)[:3])

    except L.LuaError as e:
        check(False, "the rows' owners: %s" % str(e).splitlines()[0])
        return

    # nothing carried that takes upgrades, no model planned: the page opens empty (it once failed
    # reading a plan with no tree, and the flat window's switch raised the error)
    lua.execute("REAL_CARRIED, REAL_MODELS = arsenal_workbench.carried, arsenal_workbench.planned_models\n"
                "arsenal_workbench.carried = function() return {} end\n"
                "arsenal_workbench.planned_models = function() return {} end")
    p2, err = new_page(), None
    try:
        p2.Reset(p2, None)
    except L.LuaError as e:
        err = str(e).splitlines()[0]
    lua.execute("arsenal_workbench.carried, arsenal_workbench.planned_models = REAL_CARRIED, REAL_MODELS")
    lay = layout(p2)
    atts = [r.btn.shown for r in p2.att_rows.values()]
    check(err is None and p2.cur is None and p2.title.text == "" and not any(atts) and p2.btn_install.enabled is False,
          "nothing to show: the page opens empty: %s %s %s" % (err, p2.cur, atts))
    g.free(p2)
    check(lay == want([]) and not left(p2), "and every row folded, still the page's: %s %s" % (lay, left(p2)[:3]))

    # a tree that fails to fill: logged, the page opens, its rows still its own
    lua.execute("REAL_LATER = arsenal_workbench.later; arsenal_workbench.later = function() error('boom') end")
    n = len(g.logs)
    err = None
    p3 = new_page()
    try:
        p3.Reset(p3, None)
    except L.LuaError as e:
        err = str(e).splitlines()[0]
    lua.execute("arsenal_workbench.later = REAL_LATER")
    lay = layout(p3)
    g.free(p3)
    check(err is None and len(g.logs) == n + 1 and "boom" in g.logs[n + 1] and lay == want([]) and not left(p3),
          "a tree that fails to fill: logged, the page still opens, its rows folded and its own: %s %s %s"
          % (err, list(g.logs.values())[n:], lay))


if __name__ == "__main__":
    sys.exit(main())
