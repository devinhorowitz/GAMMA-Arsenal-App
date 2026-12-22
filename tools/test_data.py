"""Run arsenal_data.script under LuaJIT against stubs of the engine, and check the catalog:
what is listed and where, what is skipped, the order, and the stat rows with their stand-ins.

    python test_data.py            the real script
    python test_data.py MUTANT     a broken copy (see MUTANTS); the run must fail
"""
import io
import math
import os
import re
import struct
import sys

from lua_jit import L

HERE = os.path.dirname(os.path.abspath(__file__))


def f32(x):
    return struct.unpack("<f", struct.pack("<f", x))[0]


def acc32(base, deltas):
    """the card's accuracy for a dispersion and upgrade changes, as the engine keeps them:
    float32 radians, val * PI / 180 left to right, each change added in float32"""
    d2r = lambda v: f32(f32(f32(v) * f32(math.pi)) / 180)
    rad = d2r(base)
    for d in deltas:
        rad = f32(rad + d2r(d))
    deg = (180.0 / math.pi) * rad
    return math.floor(max(0, (deg - 1.5) / (0 - 1.5)) * 100)
SRC = io.open(os.path.join(HERE, "..", "gamedata", "scripts", "arsenal_data.script"), encoding="latin-1").read()

# section -> fields; a stand-in for system.ltx after inheritance and DLTX
SECTIONS = {
    "wpn_ak74": dict(kind="w_rifle", inv_name="st_ak74", inv_grid_x="10", repair_type="rifle_5", ammo_class="ammo_545, ammo_545_bad, ammo_545_alt, ammo_545_ap, ammo_545_ap_bad, ammo_545_verybad",
                     hit_power="0.5, 0.5, 0.5, 0.5",
                     bullet_speed="900", condition_shot_dec="0.0005", zoom_cam_dispersion="0.5",
                     fire_modes="1, -1", inv_weight="3.3", description="st_ak74_descr", parent_section="wpn_ak74",
                     fire_dispersion_base="0.6", rpm="600", upgrades="up_gr_a, up_gr_b, risk_up_gr_wpn_fire_rate",
                     installed_upgrades="up_b1",
                     scopes="kobra, lam, ak_kit, rk_kit, missing_scope", silencer_status="2", silencer_name="wpn_sil",
                     grenade_launcher_status="2", grenade_launcher_name="wpn_gl", grenade_class="ammo_vog, ammo_vog_bad"),
    "wpn_ak74_pso": dict(kind="w_rifle", inv_name="st_ak74", inv_grid_x="10", parent_section="wpn_ak74"),
    "wpn_pm": dict(kind="w_pistol", inv_name="st_pm", inv_grid_x="1", ammo_class="ammo_9x18", upgrades="up_gr_pm",
                   scopes="pm_kit, never_kit", repair_type="pistol", misfire_start_condition="0.83",
                   misfire_start_prob="0.003", misfire_end_condition="0.1", misfire_end_prob="0.1"),
    # a copy that plays as the PM (one variant), with the same kit: the gun the kit makes is
    # made of the PM once
    "wpn_pm_copy": dict(kind="w_pistol", inv_name="st_pm", inv_grid_x="1", ammo_class="ammo_9x18", scopes="pm_kit"),
    "pm_kit": dict(inv_name="st_pm_kit"),
    # the gun the PM's kit makes: a model of its own
    "wpn_pm_pm_kit": dict(kind="w_pistol", inv_name="st_pm_tac", inv_grid_x="1", ammo_class="ammo_9x18"),
    "wpn_pm_copy_pm_kit": dict(kind="w_pistol", inv_name="st_pm_tac", inv_grid_x="1", ammo_class="ammo_9x18"),
    # fighters with a loadout of their own: an army sniper (a rank), UNISG's black ops (none),
    # and one whose loadout is missing
    "sim_sniper": dict(community="army", spec_rank="veteran"),
    "sim_blackops": dict(community="isg"),
    "sim_nobody": dict(community="stalker", spec_rank="novice"),
    "up_gr_pm": dict(elements="up_pm_sil"),
    "up_pm_sil": dict(section="up_sect_pm_sil", property="prop_silencer"),
    "up_sect_pm_sil": dict(silencer_status="2", silencer_name="wpn_sil"),
    "wpn_aps": dict(kind="w_pistol", inv_name="st_aps", inv_grid_x="2", cost="1"),
    "wpn_toz34": dict(kind="w_shotgun", inv_name="st_toz", inv_grid_x="3", scopes_sect="scope_toz",
                      fire_dispersion_base="0.75", upgrades="up_gr_t", silencer_status="2", silencer_name="toz_sil"),
    "wpn_rpg7": dict(kind="w_explosive", weapon_class="rpg7", inv_name="st_rpg", inv_grid_x="4", scope_status="1"),
    "grenade_f1": dict(kind="w_explosive", inv_name="st_f1", inv_grid_x="5"),
    "wpn_knife": dict(**{"class": "WP_KNIFE"}, kind="w_melee", inv_name="st_knife", inv_grid_x="6", ammo_class="ammo_knife",
                      repair_type="knife"),
    # repair kits: Weapon Parts Overhaul's pair for rifle_5 (the pistol's pair is not in the game),
    # sharpening stones for knives
    "cleaning_kit_r5": dict(inv_name="st_ck_r5"),
    "toolkit_r5": dict(inv_name="st_tk_r5"),
    "sharpening_stones": dict(inv_name="st_stones"),
    "ammo_knife": dict(kind="w_ammo", fake_ammo="true", inv_name="st_knife_ammo", inv_grid_x="1"),
    "mp_wpn_ak74": dict(kind="w_rifle", inv_name="st_ak74", inv_grid_x="10"),
    "wpn_addon_scope": dict(kind="w_rifle", inv_name="st_scope", inv_grid_x="7"),
    "wpn_no_name": dict(kind="w_smg", inv_grid_x="8"),
    "wpn_no_icon": dict(kind="w_smg", inv_name="st_noicon"),
    "wpn_untranslated": dict(kind="w_smg", inv_name="st_missing", inv_grid_x="9"),
    "ammo_545": dict(kind="w_ammo", inv_name="st_545", inv_name_short="st_545_s", k_bullet_speed="1.1",
                     inv_grid_x="1", k_hit="1.14", k_ap="0.027", k_air_resistance="0.25", **{"class": "AMMO"}),
    "ammo_545_ap": dict(kind="w_ammo", inv_name="st_545ap", inv_grid_x="1", k_hit="1.1", k_ap="0.047",
                        k_air_resistance="0.25", k_bullet_speed="1.5", **{"class": "AMMO"}),
    "ammo_545_bad": dict(kind="w_ammo", inv_name="st_545", inv_name_short="st_545_worn", inv_grid_x="1",
                         **{"class": "AMMO"}),
    "ammo_545_alt": dict(kind="w_ammo", inv_name="st_545", inv_name_short="st_545_s", inv_grid_x="1", k_ap="0.03",
                         **{"class": "AMMO"}),
    # ArtiGrok's: a _bad round named apart from its fresh round, a round of its own (a Grav
    # round), and a _verybad one under a name of its own, which its converter still swaps
    "ammo_545_ap_bad": dict(kind="w_ammo", inv_name="st_545_grav", inv_name_short="st_545_grav_s", inv_grid_x="1",
                            k_hit="0.78", k_ap="0.0326", k_air_resistance="0.01", k_bullet_speed="5.625",
                            **{"class": "AMMO"}),
    "ammo_545_verybad": dict(kind="w_ammo", inv_name="st_545_vb", inv_grid_x="1", **{"class": "AMMO"}),
    "ammo_9x18": dict(kind="w_ammo", inv_name="st_918", inv_grid_x="1", k_hit="0.76", k_ap="0.014",
                      k_air_resistance="0.8", k_bullet_speed="1.875", **{"class": "AMMO"}),
    "ammo_unfired": dict(kind="w_ammo", inv_name="st_unfired", inv_grid_x="1", **{"class": "AMMO"}),
    "ammo_loose_vog": dict(kind="w_ammo", grenade_ammo="true"),
    "ammo_drag": dict(kind="w_ammo", k_air_resistance="1.5"),
    "ammo_12x70_buck_self": dict(kind="w_ammo", inv_name="st_buck_self", inv_grid_x="1", k_hit="0.3", buck_shot="11",
                                 k_air_resistance="2.0", **{"class": "AMMO_S"}),
    "wpn_device": dict(kind="w_base", inv_name="st_device", inv_grid_x="1", ammo_class="ammo_battery",
                       **{"class": "WP_BINOC"}),
    "ammo_battery": dict(kind="w_ammo", inv_name="st_battery", inv_grid_x="1", **{"class": "AMMO_S"}),
    "wpn_saiga": dict(kind="w_shotgun", inv_name="st_saiga", inv_grid_x="2", hit_power="0.6, 0.6, 0.6, 0.6", bullet_speed="400",
                      ammo_class="ammo_12x70_buck, ammo_12x76_dart, ammo_12x70_buck_self", condition_shot_dec="0.001",
                      misfire_start_condition="0.7", misfire_start_prob="0.003"),
    "ammo_12x70_buck": dict(kind="w_ammo", inv_name="st_buck", inv_grid_x="1", k_hit="0.42", k_ap="0.003",
                            k_air_resistance="1.0", k_bullet_speed="1.425", buck_shot="9", **{"class": "AMMO_S"}),
    "ammo_12x76_zhekan": dict(kind="w_ammo", inv_name="st_zhekan", inv_grid_x="1", k_hit="2.7", k_ap="0.024",
                              k_air_resistance="0.8", k_bullet_speed="1.2", **{"class": "AMMO_S"}),
    "ammo_12x76_dart": dict(kind="w_ammo", inv_name="st_dart", inv_grid_x="1", k_hit="1.52", k_ap="0.042",
                            k_air_resistance="0.8", k_bullet_speed="1.25", **{"class": "AMMO"}),
    "actor": dict(),
    # guns that share a name: two that play the same, a magazine pair, a caliber pair, a pair
    # nothing tells apart (no recoil profile for the one difference), a mount pair where only
    # one has a recoil profile, and a knife's attack animation
    "wpn_fort": dict(kind="w_pistol", inv_name="st_fort", inv_grid_x="1", ammo_class="ammo_9x18", ammo_mag_size="13",
                     misfire_start_condition="0.9", misfire_start_prob="0.003", misfire_end_condition="0.1",
                     misfire_end_prob="0.1",
                     scopes="kit2"),
    # the gun the Fort-17's kit makes: the same name and play, so the same variant (a kit for looks)
    "wpn_fort_kit2": dict(kind="w_pistol", inv_name="st_fort", inv_grid_x="1", ammo_class="ammo_9x18", ammo_mag_size="13"),
    "kit2": dict(inv_name="st_kit2"),
    "wpn_fort17": dict(kind="w_pistol", inv_name="st_fort", inv_grid_x="1", ammo_class="ammo_9x18", ammo_mag_size="13"),
    "wpn_usp": dict(kind="w_pistol", inv_name="st_usp", inv_grid_x="1", ammo_class="ammo_9x19", ammo_mag_size="12"),
    "wpn_usp_45": dict(kind="w_pistol", inv_name="st_usp", inv_grid_x="1", ammo_class="ammo_45", ammo_mag_size="12"),
    "ammo_9x19": dict(kind="w_ammo", inv_name="st_919", inv_grid_x="1", k_ap="0.025", **{"class": "AMMO"}),
    "ammo_45": dict(kind="w_ammo", inv_name="st_45"),
    "wpn_mp5": dict(kind="w_smg", inv_name="st_mp5", inv_grid_x="1", ammo_class="ammo_9x19", ammo_mag_size="30",
                    scopes="kurtz", upgrades="up_gr_mp5", grenade_class="ammo_vog"),
    "up_gr_mp5": dict(elements="up_mp5_gl"),
    "up_mp5_gl": dict(section="up_sect_mp5_gl", property="prop_underbarrel_slot"),
    "up_sect_mp5_gl": dict(grenade_launcher_status="2", grenade_launcher_name="wpn_gl"),
    "wpn_mp5_kurtz": dict(kind="w_smg", inv_name="st_mp5", inv_grid_x="1", ammo_class="ammo_9x19", ammo_mag_size="20"),
    # a copy that plays as the MP5: Nimble takes either, named once
    "wpn_mp5_alt": dict(kind="w_smg", inv_name="st_mp5", inv_grid_x="1", ammo_class="ammo_9x19", ammo_mag_size="30"),
    # Nimble's MP5, for an MP5 and money
    "wpn_mp5_nimble": dict(kind="w_smg", inv_name="st_mp5_nimble", inv_grid_x="1", ammo_class="ammo_45"),
    # a gun with its own laser: every combination carries it, so its Kobra is a scope
    "wpn_isg": dict(kind="w_rifle", inv_name="st_isg", inv_grid_x="1", laser_status="true", scopes="kobra"),
    "wpn_isg_kobra": dict(kind="w_rifle", inv_name="st_isg", parent_section="wpn_isg", laser_status="true"),
    "wpn_twin_a": dict(kind="w_rifle", inv_name="st_twin", inv_grid_x="1", zoom_cam_dispersion="0.5"),
    "wpn_twin_b": dict(kind="w_rifle", inv_name="st_twin", inv_grid_x="1", zoom_cam_dispersion="0.7"),
    "wpn_mount_a": dict(kind="w_rifle", inv_name="st_mount", inv_grid_x="1", zoom_cam_dispersion="0.5", silencer_status="2"),
    "wpn_mount_b": dict(kind="w_rifle", inv_name="st_mount", inv_grid_x="1", zoom_cam_dispersion="0.5", silencer_status="0"),
    "animation_hit_wpn_knife": dict(**{"class": "WP_KNIFE"}, inv_name="st_knife", inv_grid_x="6"),
    # the AK-74's upgrade tree: group a (a1 more accurate, opens c; a2 a caliber conversion),
    # group b (b1, shipped with the gun), group c (c1 faster, c2 faster still but less accurate)
    "up_gr_a": dict(elements="up_a1, up_a2"),
    "up_a1": dict(section="up_sect_a1", property="prop_dispersion", effects="up_gr_c"),
    "up_sect_a1": dict(fire_dispersion_base="-0.15"),
    "up_a2": dict(section="up_sect_a2", property="prop_calibre, prop_silencer", effects="up_gr_c"),
    "up_sect_a2": dict(fire_dispersion_base="-0.3", ammo_class="ammo_9x19, ammo_9x19_bad"),
    "up_gr_b": dict(elements="up_b1"),
    "up_b1": dict(section="up_sect_b1", property="prop_rpm"),
    "up_sect_b1": dict(rpm="100"),
    "up_gr_c": dict(elements="up_c1, up_c2"),
    "up_c1": dict(section="up_sect_c1", property="prop_rpm"),
    "up_sect_c1": dict(rpm="50", fire_modes="1, 3, -1"),
    "up_c2": dict(section="up_sect_c2", property="prop_rpm"),
    "up_sect_c2": dict(rpm="80", fire_dispersion_base="0.6"),
    # what fits the AK-74: a scope, a kit (its combination has another name), a suppressor, a
    # launcher; the TOZ's scope comes through scopes_sect
    "kobra": dict(inv_name="st_kobra"),
    "wpn_ak74_kobra": dict(kind="w_rifle", inv_name="st_ak74", parent_section="wpn_ak74"),
    "ak_kit": dict(inv_name="st_kit"),
    "wpn_ak74_ak_kit": dict(inv_name="st_ak74_tac", parent_section="wpn_ak74"),
    "lam": dict(inv_name="st_lam"),
    "wpn_ak74_lam": dict(inv_name="st_ak74", parent_section="wpn_ak74", laser_status="true"),
    # a kit whose gun is a variant in the catalog (GAMMA's MP5K kit makes wpn_mp5_kurtz)
    "kurtz": dict(inv_name="st_kurtz"),
    # an upgrade that would take the TOZ's dispersion past zero
    "up_gr_t": dict(elements="up_t1"),
    "up_t1": dict(section="up_sect_t1", property="prop_dispersion"),
    "up_sect_t1": dict(fire_dispersion_base="-1.5"),
    # Full Upgrades' rewrite of a gun: each upgrade a group of its own in its "upgrades", while
    # the AK-74's group c still comes through a1's effects (not listed: no icon)
    "probe_fu_gun": dict(rpm="600", upgrades="up_gr_fu_a1, up_gr_fu_c1, up_gr_fu_c2"),
    "up_gr_fu_a1": dict(elements="up_a1"),
    "up_gr_fu_c1": dict(elements="up_c1"),
    "up_gr_fu_c2": dict(elements="up_c2"),
    # and of the jacket: a1, which opens c, and c1, each a group of its own
    "up_gr_fu_j_a1": dict(elements="up_j_a1"),
    "up_gr_fu_j_c1": dict(elements="up_j_c1"),
    # values only, for the card's handling as the engine keeps PDM (float32); no kind, so not listed
    "wpn_ak74_bad": dict(kind="w_rifle", inv_name="st_ak74"),
    "val_probe": dict(silencer_status="1", bullet_speed="300"),
    "pdm_probe": dict(PDM_disp_base="0.93", control_inertion_factor="1.5", fire_dispersion_base="0.3", rpm="600",
                      installed_upgrades="up_probe"),
    "up_probe": dict(section="up_sect_probe"),
    "up_sect_probe": dict(PDM_disp_base="-0.07", fire_dispersion_base="-0.035", rpm="20"),
    "wpn_sil": dict(inv_name="st_sil"),
    "wpn_gl": dict(inv_name="st_gl"),
    "ammo_vog": dict(kind="w_ammo", inv_name="st_vog", inv_grid_x="1", grenade_ammo="true", k_hit="0.8",
                     k_ap="0.035", **{"class": "S_VOG25"}),
    "ammo_vog_bad": dict(kind="w_ammo", inv_name="st_vog", inv_grid_x="1", **{"class": "S_VOG25"}),
    "scope_toz": dict(scope_name="pu_scope"),
    "pu_scope": dict(inv_name="st_pu"),
    "prt_barrel": dict(inv_name="st_barrel"),
    "mag_ak_30": dict(inv_name="st_mag30", max_mag_size="30"),
    "mag_ak_60": dict(inv_name="st_mag60", max_mag_size="60"),
    "prt_bolt": dict(inv_name="st_bolt"),
    # one name, one gun shipped with an upgrade: the card (and the tag) counts it
    "wpn_upg_a": dict(kind="w_smg", inv_name="st_upg", inv_grid_x="1", rpm="500", installed_upgrades="up_fast"),
    "wpn_upg_b": dict(kind="w_smg", inv_name="st_upg", inv_grid_x="1", rpm="600"),
    "up_fast": dict(section="up_sect_fast"),
    "up_sect_fast": dict(rpm="200"),
    # R.I.S.K.: fire rate (+12, +240 and -240 RPM, and an element of no strength), weight (-2, then
    # +2 and +1 kg), damage (+2, +40, -40 %), recoil (a gun without a recoil profile gets none)
    "risk_up_gr_wpn_fire_rate": dict(elements="risk_up_fr_a, risk_up_fr_b, risk_up_fr_c, risk_up_fr_zero"),
    "risk_up_fr_a": dict(section="risk_sect_fr_a"), "risk_sect_fr_a": dict(value="+3", rpm="+12"),
    "risk_up_fr_b": dict(section="risk_sect_fr_b"), "risk_sect_fr_b": dict(value="+60", rpm="+240"),
    "risk_up_fr_c": dict(section="risk_sect_fr_c"), "risk_sect_fr_c": dict(value="-60", rpm="-240"),
    "risk_up_fr_zero": dict(section="risk_sect_fr_zero"), "risk_sect_fr_zero": dict(value="0", rpm="-600"),
    "risk_up_gr_wpn_weight": dict(elements="risk_up_w_a, risk_up_w_b, risk_up_w_c"),
    "risk_up_w_a": dict(section="risk_sect_w_a"), "risk_sect_w_a": dict(value="+50", inv_weight="-2.0"),
    "risk_up_w_b": dict(section="risk_sect_w_b"), "risk_sect_w_b": dict(value="-50", inv_weight="+2.0"),
    "risk_up_w_c": dict(section="risk_sect_w_c"), "risk_sect_w_c": dict(value="-25", inv_weight="+1.0"),
    "risk_up_gr_wpn_damage": dict(elements="risk_up_d_a, risk_up_d_b, risk_up_d_c"),
    "risk_up_d_a": dict(section="risk_sect_d_a"), "risk_sect_d_a": dict(value="+2"),
    "risk_up_d_b": dict(section="risk_sect_d_b"), "risk_sect_d_b": dict(value="+40"),
    "risk_up_d_c": dict(section="risk_sect_d_c"), "risk_sect_d_c": dict(value="-40"),
    "risk_up_gr_wpn_recoil": dict(elements="risk_up_r_a"),
    "risk_up_r_a": dict(section="risk_sect_r_a"), "risk_sect_r_a": dict(value="+30", zoom_cam_dispersion="-0.1"),
    # armor. A jacket (light by its repair type) in two variants that differ in shock; its
    # upgrades: group a (a1 more psi, opens c; a2 more psi than a1 alone), c (c1 more psi), b
    # (b1 adds spine armor through a bones profile, burn, a belt slot, carry weight)
    "novice_outfit": dict(**{"class": "EQU_STLK"}, kind="o_light", repair_type="outfit_novice", inv_name="st_jacket",
                          inv_grid_x="1", bones_koeff_protection="prof_jacket", hit_fraction_actor="0.83",
                          burn_protection="0.4", shock_protection="0.1", radiation_protection="0.00275",
                          telepatic_protection="0", artefact_count="1", additional_inventory_weight="1.1",
                          inv_weight="5", upgrades="up_gr_j_a, up_gr_j_b"),
    "novice_outfit_b": dict(**{"class": "EQU_STLK"}, kind="o_light", repair_type="outfit_novice", inv_name="st_jacket",
                            inv_grid_x="1", bones_koeff_protection="prof_jacket", hit_fraction_actor="0.83",
                            burn_protection="0.4", shock_protection="0.2", radiation_protection="0.00275",
                            telepatic_protection="0", artefact_count="1", additional_inventory_weight="1.1",
                            inv_weight="5"),
    "prof_jacket": dict(bip01_spine="1, 0.0375", bip01_head="1, 0.0"),
    "up_gr_j_a": dict(elements="up_j_a1, up_j_a2"),
    "up_j_a1": dict(section="up_sect_j_a1", property="prop_psy", effects="up_gr_j_c"),
    "up_sect_j_a1": dict(telepatic_protection="0.06"),
    "up_j_a2": dict(section="up_sect_j_a2", property="prop_psy"),
    "up_sect_j_a2": dict(telepatic_protection="0.09"),
    "up_gr_j_c": dict(elements="up_j_c1"),
    "up_j_c1": dict(section="up_sect_j_c1", property="prop_psy"),
    "up_sect_j_c1": dict(telepatic_protection="0.05"),
    "up_gr_j_b": dict(elements="up_j_b1"),
    "up_j_b1": dict(section="up_sect_j_b1", property="prop_armor"),
    "up_sect_j_b1": dict(bones_koeff_protection_add="prof_add", burn_protection="0.2", artefact_count="1",
                         additional_inventory_weight="4.2"),
    "prof_add": dict(bip01_spine="1, 0.03"),
    # values only: a suit's carry weight with an upgrade it ships with (not listed: no kind)
    "probe_suit": dict(additional_inventory_weight="5.3", installed_upgrades="up_probe_suit"),
    "probe_suit_plain": dict(additional_inventory_weight="5.3"),
    "up_probe_suit": dict(section="up_sect_probe_suit"),
    "up_sect_probe_suit": dict(additional_inventory_weight="2"),
    # a helmet: bullets meet its head armor; it ships an upgrade (radiation, burn) in a group
    # whose other upgrade (more radiation, and opening more still) it can no longer take
    "helm_x": dict(**{"class": "E_HLMET"}, kind="o_helmet", repair_type="helmet_light", inv_name="st_helm",
                   inv_grid_x="1", bones_koeff_protection="prof_helm", hit_fraction_actor="0.7",
                   burn_protection="0.013", radiation_protection="0.002", installed_upgrades="up_h_a1",
                   upgrades="up_gr_h_a", inv_weight="2"),
    "prof_helm": dict(bip01_spine="1, 0.0", bip01_head="1, 0.30"),
    "up_gr_h_a": dict(elements="up_h_a1, up_h_a2"),
    "up_h_a1": dict(section="up_sect_h_a1", property="prop_radio"),
    "up_sect_h_a1": dict(radiation_protection="0.0055", burn_protection="0.1"),
    "up_h_a2": dict(section="up_sect_h_a2", property="prop_radio", effects="up_gr_h_b"),
    "up_gr_h_b": dict(elements="up_h_b1"),
    "up_h_b1": dict(section="up_sect_h_b1", property="prop_radio"),
    "up_sect_h_b1": dict(radiation_protection="0.03"),
    "up_sect_h_a2": dict(radiation_protection="0.02"),
    # an exoskeleton (heavy by kind, exo by repair type), a scientific suit (medium), a heavy
    # suit without a repair type (by its kind), whose profile has only a default line; a
    # template without a kind, a multiplayer suit, a helmet template without an icon
    "exo_z": dict(**{"class": "E_STLK"}, kind="o_heavy", repair_type="outfit_exo", inv_name="st_exo", inv_grid_x="1",
                  bones_koeff_protection="prof_jacket"),
    "sci_w": dict(**{"class": "EQU_STLK"}, kind="o_sci", repair_type="outfit_medium", inv_name="st_seva",
                  inv_grid_x="1"),
    "heavy_v": dict(**{"class": "EQU_STLK"}, kind="o_heavy", inv_name="st_heavy", inv_grid_x="1",
                    bones_koeff_protection="prof_default", hit_fraction_actor="0.75"),
    "prof_default": dict(default="1, 0.5"),
    "outfit_base": dict(**{"class": "E_STLK"}, repair_type="outfit_medium", inv_name="st_seva", inv_grid_x="1"),
    "mp_exo_outfit": dict(**{"class": "E_STLK"}, kind="o_heavy", inv_name="st_exo", inv_grid_x="1"),
    "tch_helmet": dict(**{"class": "E_HLMET"}, kind="o_helmet", inv_name="st_helm"),
    # who wears them: spawn sections (their factions), the census below, a monster's section
    "sim_jacket_1": dict(community="stalker"), "sim_jacket_2": dict(community="stalker"),
    "sim_story": dict(community="dolg"), "sim_monster": dict(community="tushkano"),
    "game_relations": dict(rating="novice, 3999, trainee, 5999, experienced, 9999, professional, 15999, veteran, "
                                  "23999, expert, 34999, master, 49999, legend"),
    # what else turns gear up: a knife traders sell; a pistol a trader stocks but hides, one it
    # stocks none of, one only a trade config nobody uses stocks; a story character's rifle; knives
    # in bodies' lists (one a body may hold, one the count list keeps at none, one it does not
    # name); task rewards and a spy squad's rifle; the pump station guards' rifle; Homestead's;
    # a story gift; a crafted helmet; a stash rifle with a suppressor mount; a kit that makes the
    # AK-74 a gun of its own, which no fighter's kit roll leaves as an item; a PM kit nothing
    # gives; Nimble's USP, for USPs nothing gives; a rifle and a helmet nothing gives at all
    "wpn_knife2": dict(**{"class": "WP_KNIFE"}, inv_name="st_knife2", inv_grid_x="6"),
    "wpn_knife7": dict(**{"class": "WP_KNIFE"}, inv_name="st_knife7", inv_grid_x="6"),
    "wpn_knife8": dict(**{"class": "WP_KNIFE"}, inv_name="st_knife8", inv_grid_x="6"),
    "wpn_knife9": dict(**{"class": "WP_KNIFE"}, inv_name="st_knife9", inv_grid_x="6"),
    "wpn_hidden": dict(kind="w_pistol", inv_name="st_hidden", inv_grid_x="1"),
    "wpn_zero": dict(kind="w_pistol", inv_name="st_zero", inv_grid_x="1"),
    "wpn_unused": dict(kind="w_pistol", inv_name="st_unused", inv_grid_x="1"),
    "wpn_story": dict(kind="w_rifle", inv_name="st_story", inv_grid_x="1"),
    "wpn_task": dict(kind="w_rifle", inv_name="st_task", inv_grid_x="1"),
    "wpn_task2": dict(kind="w_rifle", inv_name="st_task2", inv_grid_x="1"),
    "wpn_spy": dict(kind="w_rifle", inv_name="st_spy", inv_grid_x="1"),
    "wpn_guard": dict(kind="w_rifle", inv_name="st_guard", inv_grid_x="1"),
    "wpn_home": dict(kind="w_rifle", inv_name="st_home", inv_grid_x="1"),
    "wpn_abakan": dict(kind="w_rifle", inv_name="st_abakan", inv_grid_x="1"),
    "helm_crafted": dict(**{"class": "E_HLMET"}, kind="o_helmet", inv_name="st_helm_crafted", inv_grid_x="1"),
    # what other workshop lines make (CRAFT), values only
    "ammo_gauss": dict(), "craft_short": dict(), "craft_page3": dict(), "craft_combo": dict(),
    # an AK-101 and its 1P29 combination as GAMMA has them, its own weight with the scope's; a
    # camo copy that ships an upgrade, its 1P29 combination's own weight without the scope's
    "wpn_ak101": dict(inv_weight="3.6"),
    "wpn_ak101_1p29": dict(inv_weight="4.4", parent_section="wpn_ak101"),
    "1p29": dict(inv_weight="0.800"),
    "wpn_ak101_camo": dict(inv_weight="3.6", installed_upgrades="up_thirda_ak101"),
    "wpn_ak101_camo_1p29": dict(inv_weight="3.6", parent_section="wpn_ak101_camo", installed_upgrades="up_thirda_ak101"),
    "up_thirda_ak101": dict(section="up_sect_thirda_ak101"),
    "up_sect_thirda_ak101": dict(inv_weight="+0.15"),
    "wpn_multi": dict(kind="w_rifle", max_uses="3", cost="3000"),
    "wpn_stash_sil": dict(kind="w_rifle", inv_name="st_stash_sil", inv_grid_x="1", silencer_status="2",
                          silencer_name="stash_sil", cost="5000"),
    "rk_kit": dict(inv_name="st_rk_kit"),
    "wpn_ak74_rk_kit": dict(kind="w_rifle", inv_name="st_ak74_rk", inv_grid_x="1", parent_section="wpn_ak74_rk_kit"),
    "never_kit": dict(inv_name="st_never_kit"),
    "wpn_pm_never_kit": dict(kind="w_pistol", inv_name="st_pm_never", inv_grid_x="1", parent_section="wpn_pm_never_kit"),
    "wpn_usp_nimble": dict(kind="w_pistol", inv_name="st_usp_nimble", inv_grid_x="1"),
    "wpn_nothing": dict(kind="w_rifle", inv_name="st_nothing", inv_grid_x="1"),
    "helm_never": dict(**{"class": "E_HLMET"}, kind="o_helmet", inv_name="st_helm_never", inv_grid_x="1"),
}
SECTIONS["novice_outfit"]["cost"] = "7290"
SECTIONS["exo_z"]["cost"] = "176027"
SECTIONS["helm_x"]["cost"] = "30000"
# What goes on the guns is listed in its own right where it has an icon: the Kobra (the AK-74's,
# the ISG's and the MP5's scope), the LAM (a laser module on the AK-74, a scope on the ISG, which
# has its own laser), the kits, the PBS-1 and a lighter suppressor of its name (the USP's, which turns up nowhere), the
# GP-25 and the TOZ's PU; the MP5K kit has no icon. A gun with a built-in suppressor keeps it.
for _s in ("kobra", "ak_kit", "lam", "wpn_sil", "wpn_gl", "pu_scope", "rk_kit", "never_kit", "pm_kit", "kit2"):
    SECTIONS[_s]["inv_grid_x"] = "11"
SECTIONS["kobra"]["inv_weight"] = "0.3"
SECTIONS["wpn_sil"]["inv_weight"] = "0.2"
SECTIONS["wpn_sil_light"] = dict(inv_name="st_sil", inv_grid_x="11", inv_weight="0.1")
SECTIONS["wpn_usp"].update(silencer_status="2", silencer_name="wpn_sil_light")
SECTIONS["wpn_isg"]["scopes"] = "kobra, lam"
SECTIONS["wpn_isg_lam"] = dict(kind="w_rifle", inv_name="st_isg", parent_section="wpn_isg", laser_status="true")
SECTIONS["wpn_mp5"]["scopes"] = "kurtz, kobra"
SECTIONS["wpn_mp5_kobra"] = dict(kind="w_smg", inv_name="st_mp5", parent_section="wpn_mp5")
SECTIONS["wpn_builtin_sil"] = dict(silencer_status="1", silencer_name="wpn_sil")
# a gun whose launcher mount names another gun: that stays a launcher, not an accessory too
SECTIONS["wpn_saiga"].update(grenade_launcher_status="2", grenade_launcher_name="wpn_rpg7")
# a scope that is a kit on one gun (the Saiga's combination with it has a name of its own) stays a
# scope, as it is on three
SECTIONS["wpn_saiga"]["scopes"] = "kobra"
SECTIONS["wpn_saiga_kobra"] = dict(kind="w_shotgun", inv_name="st_saiga_kobra", parent_section="wpn_saiga")
PARTS = {"con_parts_list": dict(wpn_ak74="prt_barrel, prt_bolt, prt_gone", wpn_saiga="prt_barrel, prt_bolt")}
TEXT = {"st_saiga": "Saiga-12", "st_buck": "12x70 Buckshot", "st_zhekan": "12x76 Slug", "st_dart": "12x76 Dart",
        "st_knife_ammo": "Knife", "st_unfired": "Unfired Round", "st_buck_self": "Home-made Buckshot",
        "st_device": "UPD", "st_battery": "Battery", "st_arsenal_tag_ap": "AP %s",
        "st_arsenal_tag_hit": "Damage x%s", "st_trader_a": "Sidorovich", "st_trader_b": "Owl", "st_trader_c": "Beard",
        "st_mech_1": "Mechanic One", "st_mech_2": "Mechanic Two",
        "st_ak74": "AK-74", "st_pm": "PM", "st_aps": "Stechkin APS", "st_toz": "TOZ-34", "st_rpg": "RPG-7",
        "st_f1": "F1", "st_knife": "Knife", "st_scope": "Scope", "st_noicon": "No icon",
        "st_545": "5.45x39 FMJ", "st_545_s": "5.45 FMJ", "st_545_worn": "5.45 FMJ (worn)", "st_545ap": "5.45x39 AP", "st_918": "9x18",
        "st_545_grav": "5.45x39 Grav", "st_545_grav_s": "5.45 AP+", "st_545_vb": "5.45x39 Surplus",
        "st_ak74_descr": "A rifle.", "st_fort": "Fort-17", "st_usp": "USP", "st_919": "9x19 FMJ",
        "st_45": "Cartridge .45 ACP", "st_mp5": "MP5", "st_twin": "Twin", "st_mount": "Mount",
        "st_kobra": "Kobra", "st_kit": "Tactical Kit", "st_ak74_tac": "AK-74 Tactical", "st_sil": "PBS-1",
        "st_gl": "GP-25", "st_vog": "VOG-25", "st_pu": "PU", "st_upg": "Upgr",
        "st_barrel": "Barrel", "st_bolt": "Bolt", "st_lam": "LAM", "st_kurtz": "MP5K kit", "st_kit2": "Fort kit",
        "st_mag30": "AK-74 Magazine", "st_mag60": "AK-74 Drum", "st_mp5_nimble": "MP5 Frasier",
        "st_pm_kit": "PM kit", "st_pm_tac": "PM Tactical", "st_ck_r5": "Type C Cleaning Kit",
        "st_tk_r5": "Type C Repair Kit", "st_stones": "Sharpening Stones",
        "st_isg": "ISG Rifle", "st_camo_base": "Base", "st_camo_tan": "Tan",
        "st_petrenko": "Petrenko", "st_jacket": "Jacket", "st_helm": "Helmet",
        "st_knife2": "Scout Knife", "st_knife7": "Monolith Blade", "st_knife8": "Kukri", "st_knife9": "Tomahawk",
        "st_hidden": "Hidden Pistol", "st_zero": "Zero Pistol", "st_unused": "Unused Pistol", "st_story": "Story Rifle",
        "st_task": "Task Rifle", "st_task2": "Task Rifle Two", "st_spy": "Spy Rifle", "st_guard": "Guard Rifle",
        "st_home": "Home Rifle", "st_abakan": "AN-94", "st_helm_crafted": "Cloth Mask", "st_stash_sil": "Stash Rifle",
        "st_rk_kit": "RK kit", "st_ak74_rk": "AK-74 RK", "st_never_kit": "Never kit", "st_pm_never": "PM Never",
        "st_usp_nimble": "USP Nimble", "st_nothing": "Nothing Rifle", "st_helm_never": "Never Helmet",
        "st_strelok": "Strelok", "st_exo": "Exoskeleton", "st_seva": "SEVA", "st_heavy": "Heavy Suit",
        "ui_inv_outfit_fire_wound_protection": "%c[0,255,255,255]Ballistic Res", "ui_inv_ap_res": "BR Class",
        "ui_inv_outfit_burn_protection": "Burn Res", "ui_inv_outfit_shock_protection": "Shock Res",
        "ui_inv_outfit_radiation_protection": "Radiation Res", "ui_inv_outfit_telepatic_protection": "Psy Res",
        "ui_inv_outfit_artefact_count": "Belt Slots", "ui_inv_outfit_additional_weight": "Weight Carried",
        "ui_inv_outfit_speed": "Movespeed", "st_perc": "%", "st_kg": "kg",
        "st_camo_woodland": "Woodland"}
# Arsenal's own strings, so the tags read as in game
TEXT.update(re.findall(r'<string id="([^"]+)">\s*<text>(.*?)</text>',
                       io.open(os.path.join(HERE, "..", "gamedata", "configs", "text", "eng", "st_arsenal.xml"),
                               encoding="cp1251").read(), re.S))
TEXT["st_saiga_kobra"] = "Saiga Kobra"
RECOIL = {"wpn_ak74": dict(s="0.2, 0.3", e="0:0.5, 0.1:0"), "wpn_mount_a": dict(s="0.2, 0.3", e="0:0.5, 0.1:0")}

FACTIONS = ["stalker", "dolg", "freedom", "csky", "ecolog", "killer", "army", "bandit", "monolith", "zombied",
            "renegade", "greh", "isg"]
# ini files of ordered lines (key, value): name -> section -> lines
# NPC loadouts: Loners have three ranks of their own (a slot with a missing gun, a gun weighted
# 0 and a line without a weight), the rest of theirs fall to the faction's loadout; every other
# faction has none and falls to the default. A mount whose chance is 0 never comes: the TOZ's
# suppressor at the default chance, 0 at this economy (2), and at the sniper's 0 (Duty masters'
# RAPTR line), the Saiga's scope at its line's 0; the AK-74's at its line's 100
NPC = {
    "settings": [("default_sil_chance", "25,0,25,25")],
    "default": [("primary", "def_primary")],
    "def_primary": [("wpn_pm:0:r", "")],
    "stalker": [("primary", "vet_primary"), ("secondary", "vet_secondary"), ("extra", "vet_extra")],
    "vet_primary": [("wpn_toz34:4:0:5", "")],
    "vet_secondary": [("wpn_saiga:1:0:5:0", "")],
    # a Kobra carried loose: still never word of mouth
    "vet_extra": [("kobra:0:0:5", "")],
    "stalker_novice": [("primary", "st_primary"), ("secondary", "st_secondary")],
    "stalker_trainee": [("primary", "st_primary")],
    "stalker_legend": [("primary", "st_primary")],
    "st_primary": [("wpn_ak74:r:0:30:d:d:100", ""), ("wpn_mp5:0:r:10", ""), ("wpn_mp5_kurtz:0:0", ""),
                   ("wpn_gone:0:0:50", ""), ("wpn_aps:0:0:0", "")],
    "st_secondary": [("wpn_pm:0:r", "")],
    "loadouts_per_name": [("sim_sniper", "loadout_sniper"), ("sim_blackops", "loadout_blackops"),
                          ("sim_nobody", "loadout_missing")],
    "loadout_sniper": [("primary", "sniper_primary")],
    "sniper_primary": [("wpn_ak74:1:0:10", ""), ("wpn_toz34:4:0:30:100:100:0", "")],
    "loadout_blackops": [("primary", "blackops_primary")],
    "blackops_primary": [("wpn_mp5:5:1", "")],
    # scopes no NPC gun gets
    "scope_blacklist": [("lam", "true")],
}
# stashes: the PM barred at economy 2, the APS too cheap, the TOZ at a tier no roll beats, the
# MP5's kind in no table, the RPG-7 in rare stashes only, the AK-74's scoped copy a tier up, a
# multi-use item with a use gone (tier 3.4 less half a use: 3) sharing the AK-74's pool
TREASURE = {
    "settings_common": [("min_weight", "1000"), ("max_weight", "1400")],
    "settings_rare": [("min_weight", "2000"), ("max_weight", "2400")],
    "possible_items": [("wpn_ak74", ""), ("wpn_ak74_kobra", ""), ("wpn_pm", "2"), ("wpn_toz34", ""), ("wpn_mp5", ""),
                       ("wpn_rpg7", ""), ("wpn_aps", ""), ("novice_outfit", ""), ("wpn_stash_sil", ""),
                       ("wpn_multi__2", "")],
    "kind_tier_effect_common": [("w_rifle", "7, 600, 1,1, 0.8,1, 0.75,1, 0.6,1, 0.05,1"),
                                ("w_pistol", "5, 600, 1,1, 0.8,1, 0.75,1, 0.3,1, 0.01,1"),
                                ("w_shotgun", "7, 600, 1,1, 0.8,1, 0.75,1, 0.6,1, 0.05,1")],
    "kind_tier_effect_rare": [("w_rifle", "10, 600, 1,1, 0.8,1, 0.75,1, 0.6,1, 0.05,1"),
                              ("w_explosive", "5, 500, 1,1, 0.8,1.25, 0.75,1.5, 0.6,1.5, 0.5,1.5")],
}
TIERS = {"wpn_ak74": [("tier", "3")], "wpn_ak74_kobra": [("tier", "3.6")], "wpn_pm": [("tier", "1")],
         "wpn_toz34": [("tier", "5")], "wpn_mp5": [("tier", "2")], "wpn_rpg7": [("tier", "2")], "wpn_aps": [("tier", "1")],
         "wpn_stash_sil": [("tier", "2")], "wpn_multi": [("tier", "3.4")]}
# new-game kits: a knife for everyone, the PM at two prices, the TOZ on the easiest economy only,
# an MP5 that the injector adds for Loners, a USP it takes out, a gun the game lacks
KITS = {f + "_loadout": [("wpn_knife", "false,1,0")] for f in FACTIONS}
KITS["stalker_loadout"] += [("wpn_pm", "true,1,90"), ("wpn_toz34", "true,1,650,1"), ("wpn_usp_45", "true,1,200"),
                            ("wpn_gone", "true,1,5")]
KITS["bandit_loadout"] += [("wpn_pm", "true,1,90"), ("wpn_toz34", "true,1,650,1"), ("wpn_mp5", "true,1,400")]
KITS["dolg_loadout"] += [("wpn_pm", "true,1,120")]
SPEED = {"speed": [("novice_outfit", "1.1"), ("novice_outfit_b", "1.1")]}
# the census (tools/census.py): per spawn section its characters per rank and those wearing each
# visual; two visuals of one section drop the jacket's two variants, one visual drops both
CENSUS = {
    "sim_jacket_1": [("characters", "novice:4, trainee:3"), ("vis_jacket", "novice:2, trainee:2"),
                     ("vis_jacket_b", "novice:1"), ("vis_exo", "novice:1"), ("vis_twice", "trainee:1")],
    "sim_jacket_2": [("characters", "novice:4"), ("vis_jacket", "novice:1"), ("vis_none", "novice:3")],
    "sim_story": [("characters", "special:1"), ("vis_helm", "special:1")],
    # the trade configs some NPC uses (not trade_unused), and a story character's gear
    "arsenal_trade": [("trade_a", "st_trader_a"), ("trade_b", "st_trader_b, st_trader_c"),
                      ("trade_generic_mechanic", "st_mech_1, st_mech_2"), ("trade_nobody", "-")],
    "arsenal_supplies": [("wpn_story", "st_strelok, GENERATE_NAME_x")],
    # who offers the Armor Exchange's dialogs: Duty's a named trader, the Loners' a name with no
    # text (so nobody), the Military's nobody at all
    "arsenal_dialogs": [("armor_exchange_insider_duty", "st_petrenko"),
                        ("armor_exchange_insider_loner", "st_nobody")],
    "sim_monster": [("characters", "novice:1"), ("vis_jacket", "novice:1")],
}
# death_manager's table: a visual's suit and helmet; a visual that drops nothing
DEATH = {"outfit_by_visual": [("vis_jacket", "novice_outfit,helm_x"), ("vis_jacket_b", "novice_outfit_b"),
                              ("vis_exo", "exo_z"), ("vis_helm", ",helm_x"), ("vis_none", ""),
                              ("vis_twice", "novice_outfit,novice_outfit_b")],
         "outfit_drop_settings": [("cost_start", "25000"), ("rank_multiplier", "20")],
         # bodies' item lists, and how many of an item a body may hold
         "item_count": [("wpn_knife7", "1, 1"), ("wpn_knife8", "0, 0"), ("ammo_545", "0, 0"), ("ammo_545_ap", "0, 0"),
                        ("ammo_545_bad", "1, 3"), ("ammo_12x76_dart", "1, 2"), ("ammo_12x76_zhekan", "1, 1"),
                        ("ammo_12x70_buck", "0, 0"), ("ammo_9x19", "1, 2"), ("ammo_unfired", "1, 1"),
                        ("ammo_loose_vog", "1, 1")],
         "monolith_master": [("wpn_knife7", "0.01"), ("wpn_knife8", "0.5")],
         "stalker": [("wpn_knife9", "0.3"), ("ammo_unfired", "0.5"), ("ammo_loose_vog", "0.5")]}
# a trader: what its sell filter hides (no value; the kit and the round, each from some customers
# only, are for sale), its supplies (count, chance), by goodwill
TRADE_A = {"trader": [("buy_supplies", "{+heavy_pockets} supplies_2, supplies_1"),
                      ("sell_condition", "{+heavy_pockets} trade_sell_2, trade_sell")],
           "trade_sell": [("wpn_hidden", ""), ("wpn_knife2", "1, 1"), ("pm_kit", "")],
           "trade_sell_2": [("wpn_hidden", ""), ("wpn_knife2", "1, 1"), ("ammo_vog", "")],
           "supplies_1": [("wpn_knife2", "1, 1"), ("wpn_hidden", "1, 1"), ("wpn_zero", "0, 1"), ("pm_kit", "1, 0.5")],
           "supplies_2": [("kobra", "2, 0.3"), ("ammo_vog", "1, 1")]}
# a trader's tiers by goodwill (one tier for either of two factions, or Heavy Pockets); a
# mechanic's by the toolkits brought; a config whose characters have no names, by a drug kit
TRADE_B = {"trader": [("buy_supplies", "{=actor_goodwill_ge(stalker:1000)} supplies_3, {=heavy_pockets_functor()} "
                       "supplies_3, {=actor_goodwill_ge(dolg:500)} supplies_2, {=actor_goodwill_ge(stalker:500)} "
                       "supplies_2, supplies_1")],
           "supplies_1": [("ammo_9x18", "10, 1")],
           "supplies_2": [("ammo_9x18", "10, 1"), ("ammo_545", "5, 0.5")],
           "supplies_3": [("ammo_9x18", "10, 1"), ("ammo_545", "5, 0.5"), ("ammo_545_ap", "2, 0.3"),
                          ("ammo_545_alt", "5, 1")]}
TRADE_MECH = {"trader": [("buy_supplies", "{=toolkit_task_done(2)} supplies_3, {=toolkit_task_done(1)} supplies_2, "
                          "supplies_1")],
              "supplies_1": [("wpn_knife2", "1, 1")], "supplies_2": [("ammo_545", "5, 1")],
              "supplies_3": [("ammo_545", "5, 1")]}
TRADE_NOBODY = {"trader": [("buy_supplies", "{=drugkit_task_done()} supplies_2, supplies_1")], "supplies_1": [],
                "supplies_2": [("ammo_9x18", "1, 1")]}
TRADE_UNUSED = {"trader": [("buy_supplies", "supplies_1")], "supplies_1": [("wpn_unused", "1, 1")]}
# task configs: an item reward, a random one (one choice a section the game lacks), a spy squad's gun
TASKS = {"task_a": [("on_complete", "%=reward_item(wpn_task) =give_money(100)%")],
         "task_b": [("on_complete", "{+done} %=reward_random_item(helm_reward:wpn_task2)%")],
         "task_spy": [("task_loadout_other", "wpn_spy")]}
# workshop recipes (craft.ltx as GAMMA's Artefacts Reinvention writes it): a helmet; a gauss round
# keyed a_ (its [6] page keys gauss and grenade rounds a_, b_, c_); one line short of a part's
# count; a page after a missing number and [item_combination], neither of which ui_workshop reads
CRAFT = {"1": [("title", "st_craft"), ("x_helm_crafted", "1, recipe_basic_0, prt_o_fabrics_1,5, glue_a,1"),
               ("a_ammo_gauss", "5, recipe_expert_0, af_ring,1,prt_i_copper,1,prt_i_scrap,2,batteries_dead,3"),
               ("y_craft_short", "1, recipe_basic_0, prt_o_fabrics_1,5, glue_a")],
         "3": [("x_craft_page3", "1, recipe_basic_0, prt_o_fabrics_1,5, glue_a,1")],
         "item_combination": [("x_craft_combo", "5, recipe_ammo_0, prt_i_scrap,4,grenade_f1,1")]}
# the ammo maker's recipes (items\ammo\importer.ltx): a round, ArtiGrok's numbered recipe for its
# anomalous round, and a round the game lacks
AMMO_RECIPES = {"ammo_vanilla": [("ammo_9x18", "5, recipe_ammo_0, casing_p,1"),
                                 ("ammo_545_ap_bad_1", "5, recipe_ammo_0, ammo_545_ap,1, powder_battery,2"),
                                 ("ammo_gone", "5, recipe_ammo_0, casing_p,1")]}
# ArtiGrok's ini_ammo (ammo\importer.ltx): the Grav round's effects and how it fares against
# mutants, pseudogiants and stalkers; an ordinary round at ArtiGrok's mutant default; buckshot
# with a second effect only
ARTI_AMMO = {"ammo_545_ap_bad": [("special", "grav"), ("special_2", "flinch"), ("flinch", "20"), ("mutant_mod", "1"),
                                 ("gigant_mod", "0.9"), ("stalker_mod", "1.1")],
             "ammo_545": [("mutant_mod", "0.85")],
             "ammo_12x70_buck": [("special_2", "fire"), ("burn_stacks", "3")]}
FILES = {r"items\settings\npc_loadouts\npc_loadouts.ltx": NPC, r"items\settings\new_game_loadouts.ltx": KITS,
         "treasure": TREASURE, "tiers": TIERS, r"items\settings\outfit_speed.ltx": SPEED,
         r"plugins\arsenal_census.ltx": CENSUS, "death": DEATH, r"items\trade\trade_a.ltx": TRADE_A,
         r"items\trade\trade_unused.ltx": TRADE_UNUSED, r"items\trade\trade_b.ltx": TRADE_B,
         r"items\trade\trade_generic_mechanic.ltx": TRADE_MECH, r"items\trade\trade_nobody.ltx": TRADE_NOBODY, "tasks": TASKS, "craft": CRAFT,
         r"items\ammo\importer.ltx": AMMO_RECIPES, r"ammo\importer.ltx": ARTI_AMMO}

# ArtiGrok Ballistics' scripts as Arsenal meets them, written from what they do: cxv_artigrok_bo
# (its ini_ammo, true_falloff, integrated_silencer, hp_rounds and momo_do_falloff, which records
# each call) and cxv_ammo_stats_tbl (its tooltip's functions); and the ammo maker
ARTIGROK = r"""
local ini = ini_file("ammo\\importer.ltx")
local function imp(sec, key) return ini:r_float_ex(sec, key) end
FALLOFF_CALLS = {}
cxv_artigrok_bo = { ini_ammo = ini, true_falloff = true, integrated_silencer = { wpn_saiga = true },
    hp_rounds = { ammo_545_ap_bad = 2 } }
-- all of it up to 5 m plus the gun's bullet speed times the round's, then less by the round's
-- air resistance (less still past a faster gun's own speed), to 1/50 at most; to three decimals
function cxv_artigrok_bo.momo_do_falloff(dist, sec, w_speed, a_speed, air, w_base, boost)
    FALLOFF_CALLS[#FALLOFF_CALLS + 1] = { dist, sec, w_speed, a_speed, air, w_base, boost }
    if dist == 0 then return 1 end
    local reach = 5 + w_speed * a_speed * boost
    air = air * boost / math.max(w_speed / w_base, 1)
    local f = math.min(math.max(1 + (dist - reach) * 0.05 * (air * 0.5 / (1.2 - air)), 1), 50)
    return math.floor(1 / f * 1000 + 0.5) / 1000
end
cxv_ammo_stats_tbl = {}
function cxv_ammo_stats_tbl.prop_ap(obj, sec) return math.floor((ini_sys:r_float_ex(sec, "k_ap") or 0) * 1000) end
local function against(key, default)
    return function(obj, sec)
        local v = imp(sec, key) or default
        return v ~= default and math.floor(100 * (v - default) + 0.5) or 0
    end
end
cxv_ammo_stats_tbl.prop_mutant_mod = against("mutant_mod", 0.85)
cxv_ammo_stats_tbl.prop_gigant_mod = against("gigant_mod", 0.85)
cxv_ammo_stats_tbl.prop_stalker_mod = against("stalker_mod", 1)
function cxv_ammo_stats_tbl.prop_nopen(obj, sec)
    local hp = cxv_artigrok_bo.hp_rounds[sec]
    return hp and ((1 + (imp(sec, "flinch") or 0) * 0.01) / hp - 1) * 100 or 0
end
function cxv_ammo_stats_tbl.get_special_string(s, sec)
    if s == "flinch" then return imp(sec, "flinch") .. "% chance to stagger" end
    if s == "fire" then return imp(sec, "burn_stacks") .. " burn stacks" end
    return s
end
ammo_maker, workshop_autoinject = {}, {}
"""

STUBS = r"""
local S, T, R, P, F = ...
local function ini(tbl)
    local o = {}
    function o:r_string_ex(sec, key) local s = tbl[sec]; return s and s[key] end
    function o:r_float_ex(sec, key) local v = self:r_string_ex(sec, key); return v and tonumber(v) end
    function o:r_bool_ex(sec, key)
        local v = self:r_string_ex(sec, key)
        if v == nil then return nil end
        return v == "true" or v == "1" or v == "on" or v == "yes"
    end
    function o:section_exist(sec) return tbl[sec] ~= nil end
    function o:section_for_each(fn)
        local names = {}
        for k in pairs(tbl) do names[#names + 1] = k end
        table.sort(names)
        for _, k in ipairs(names) do if fn(k) then return end end
    end
    return o
end
-- an ini file of ordered lines, sec -> { { key, value }, ... }; like the engine's, reading the
-- lines of a missing section fails
local function lini(tbl)
    local o = {}
    function o:section_exist(sec) return tbl[sec] ~= nil end
    function o:line_exist(sec, key)
        for _, l in ipairs(tbl[sec] or {}) do if l[1] == key then return true end end
        return false
    end
    function o:line_count(sec) assert(tbl[sec], "line_count on a missing section"); return #tbl[sec] end
    function o:r_line_ex(sec, i, a, b)
        assert(tbl[sec], "r_line_ex on a missing section")
        local l = tbl[sec][i + 1]
        return true, l[1], l[2]
    end
    function o:r_string_ex(sec, key)
        local v
        for _, l in ipairs(tbl[sec] or {}) do if l[1] == key then v = l[2] end end
        return v
    end
    function o:r_float_ex(sec, key) local v = self:r_string_ex(sec, key); return v and tonumber(v) end
    function o:section_for_each(fn)
        local names = {}
        for k in pairs(tbl) do names[#names + 1] = k end
        table.sort(names)
        for _, k in ipairs(names) do if fn(k) then return end end
    end
    return o
end
ini_sys = ini(S)
OPENED = {}
function ini_file(name)
    OPENED[name] = (OPENED[name] or 0) + 1
    return F[name] and lini(F[name]) or ini(R)
end
-- the stash script: its ini files, and its level lists as locals of the functions that use them
local map_tiers = { l01_escape = { 1, 1, 2 }, l02_garbage = { 2, 3 }, l03_agroprom = { 3, 3, 4 },
    l08_yantar = { 3, 4, 4, 4 }, lab = { 4, 4 }, l10_radar = { 4, 5 } }
local blacklisted_maps = { lab = true }
treasure_manager = { ini_treasure = lini(F.treasure), ini_tiers = lini(F.tiers) }
function treasure_manager.set_random_stash() return map_tiers end
function treasure_manager.box_in_valid_map(lvl) return not blacklisted_maps[lvl] end
ECO = 2
local toolkit_map = { rifle_5 = { "cleaning_kit_r5", "toolkit_r5" }, pistol = { "cleaning_kit_p", "toolkit_p" } }
zzzz_arti_jamming_repairs = {}
function zzzz_arti_jamming_repairs.get_suitable_kit(obj, clean) return toolkit_map end
function GetItemList(typ)
    if typ ~= "repair" then return {} end
    return { sharpening_stones = { knife = true }, glue_a = { outfit = true }, cleaning_kit_r5 = { rifle_5 = true } }
end

-- 3DSS's camo system: its loaded configs and checks as locals of the functions that use them
-- (copies of the real ones). The AK-74 in Base, Tan (to discover; Loners drop it rarely,
-- Military commonly, Bandits too but they carry no AK-74) and Woodland (to discover, and
-- discovered; UNISG drops it but carries no AK-74, Loners never); a PM camo that is not the
-- AK-74's; the MP5's Base under two sections of one variant.
local CAMO_W = { common = 50, uncommon = 25, rare = 10, very_rare = 4, legendary = 1, none = 0 }
local config_files = {
    { name = "ak.ltx", section_order = { "wpn_ak74", "wpn_ak74_tan", "wpn_ak74_woodland", "wpn_pm_tan" },
      sections = {
        wpn_ak74 = { label = "st_camo_base", icon = "black", drop_factions = {}, faction_rarities = {} },
        wpn_ak74_tan = { label = "st_camo_tan", icon = "tan", unlock_required = true, rarity = "rare",
            drop_factions = { stalker = true, army = true, bandit = true }, faction_rarities = { army = "common" } },
        wpn_ak74_woodland = { label = "st_camo_woodland", icon = "woodland", unlock_required = true, rarity = "rare",
            drop_factions = { isg = true, stalker = true }, faction_rarities = { stalker = "none" } },
        wpn_pm_tan = { label = "st_camo_tan", icon = "tan", drop_factions = {}, faction_rarities = {} },
      } },
    { name = "mp5.ltx", section_order = { "wpn_mp5", "wpn_mp5_alt" }, sections = {
        wpn_mp5 = { label = "st_camo_base", icon = "black", drop_factions = {}, faction_rarities = {} },
        wpn_mp5_alt = { base = "wpn_mp5_alt", label = "st_camo_base", icon = "black", drop_factions = {},
            faction_rarities = {} },
      } },
}
local unlocked_sections = { ["ak.ltx|wpn_ak74_woodland"] = true }
local function target_belongs_to_weapon(file_data, base_section, target_section)
    if not file_data.sections[base_section] then return false end
    if target_section == base_section then return true end
    local section_data = file_data.sections[target_section]
    if section_data and section_data.base then return section_data.base == base_section end
    return string.sub(target_section, 1, #base_section + 1) == base_section .. "_"
end
local function label_for(file_data, base_section, target_section)
    local d = file_data.sections[target_section]
    return d and d.label and game.translate_string(d.label) or target_section
end
local function camo_is_unlocked(file_data, section)
    local d = file_data.sections[section]
    if not d or not d.unlock_required then return true end
    return unlocked_sections[file_data.name .. "|" .. section] == true
end
local function camo_can_drop_for(d, faction)
    if next(d.drop_factions) and not (faction and d.drop_factions[faction]) then return false end
    local r = faction and d.faction_rarities[faction]
    if r == nil then r = d.rarity end
    if r ~= nil then return (CAMO_W[r] or 0) > 0 end
    return false
end
local function camo_rarity_weight(d, faction, default)
    local r = faction and d.faction_rarities[faction]
    if r == nil then r = d.rarity end
    if r ~= nil then return CAMO_W[r] or 0 end
    return default and CAMO_W[default] or 0
end
z_3dss_gamma_camo_system = {}
function z_3dss_gamma_camo_system.get_camo_options(weapon)
    return { config_files, target_belongs_to_weapon, label_for, camo_is_unlocked }
end
function z_3dss_gamma_camo_system.assign_drop_camo(weapon, faction)
    return { camo_can_drop_for, camo_rarity_weight }
end
RAG = false
game_achievements = { has_achievement = function(a) return a == "rag_and_bone" and RAG end }
game_difficulties = { get_eco_factor = function(k)
    if k == "outfit_drops" then return OUTFIT_DROPS end
    return k == "type" and ECO or nil
end }
-- the kit injector: an MP5 for Loners and Bandits, an RPG-7 for Loners on the harder economies,
-- the AK-74 given to everyone, the USP taken out
new_game_loadout_injector_mcm = {
    loadout_removed_items = { wpn_usp_45 = true },
    loadout_items = {
        wpn_mp5 = { { section = "wpn_mp5", points = 400, faction = { stalker = true, bandit = true }, economy = {} } },
        wpn_rpg7 = { { section = "wpn_rpg7", points = 300, faction = { stalker = true },
                       economy = { st_econ_2 = true, st_econ_3 = true } } },
        wpn_ak74 = { { section = "wpn_ak74", faction = {}, economy = {}, add_to_inventory = true } },
    },
}
game = { translate_string = function(k) return T[k] or k end }
function normalize(v, mn, mx) return (v - mn) / (mx - mn) end
-- _g's item lists: a weapon whose first ammo is fake ammo (a knife's) is a fake_ammo_wpn
function IsItem(typ, sec)
    if typ ~= "fake_ammo_wpn" then return nil end
    local a = (S[sec] and S[sec].ammo_class or ""):match("^%s*([^,%s]+)")
    return a and S[a] and S[a].fake_ammo == "true" or nil
end
utils_item = { get_ammo = function(sec, id)
    local out = {}
    for a in (S[sec] and S[sec].ammo_class or ""):gmatch("[^,%s]+") do out[#out + 1] = a end
    return out
end }
-- as the game: the section's value plus the changes of the upgrades it ships with
function utils_item.get_param(sec, id, param, typ, add)
    local s = S[sec]
    local v = s and s[param] and tonumber(s[param])
    if v == nil then return nil end
    for u in (s.installed_upgrades or ""):gmatch("[^,%s]+") do
        local ps = S[u] and S[u].section
        local d = ps and S[ps] and S[ps][param] and tonumber(S[ps][param])
        if d then v = v + d end
    end
    return v
end
itms_manager = { ini_parts = ini(P), ini_death = lini(F.death), ini_craft = lini(F.craft) }
task_manager = { task_ini = lini(F.tasks) }
-- the pump station guards' guns ({ gun, ammo }) and Homestead's stash loot, as locals of the
-- functions that use them
local _GUNS_FOR_GUARDS = { { "wpn_guard", "ammo_9x18" } }
tasks_pump_station_defense = {}
function tasks_pump_station_defense.spawn_and_set() return _GUNS_FOR_GUARDS end
local gamma_yellow_loot = { [1] = { "wpn_home", "lead_box" } }
stalker_camp_builder = {}
function stalker_camp_builder.generate_gamma_stash_loot() return gamma_yellow_loot end
-- GAMMA's drop chances (its MCM values), and death_manager's rare suits: the exoskeleton
local DROP = { outfit_light_chance = 70, outfit_medium_chance = 50, outfit_exo_chance = 10, helmet_light_chance = 60 }
outfit_drop_mcm = { get_config = function(k) return DROP[k] end }
death_manager = { rare_armors = { exo_z = true } }
-- the Armor Exchange's tables: Duty gives the SEVA for the jacket or the exoskeleton (or a suit
-- the game lacks), the exoskeleton for the SEVA; the Military and the Loners give suits too
grok_armor_convert = {
    dolg_medium = { cost = 10000, reward = "sci_w", novice_outfit = true, exo_z = true, gone_suit = true },
    dolg_exo = { cost = 45000, reward = "exo_z", sci_w = true },
    army_medium = { cost = 1, reward = "heavy_v", novice_outfit_b = true },
    loner_light = { cost = 1, reward = "heavy_v", novice_outfit = true },
}
-- Nimble's script, with the one price these tests use
NimbleTrade = { MP5Cost = 65000, USPCost = 1000 }
-- Mags Redux's binder: the AK-74 takes the "ak_545" group (a drum, a box, and a section gone)
magazine_binder = {
    get_weapon_base_type = function(sec) return sec == "wpn_ak74" and "ak_545" or false end,
    get_mags_for_basetype = function(bt) return bt == "ak_545" and { "mag_ak_60", "mag_ak_30", "mag_gone" } or nil end,
}
utils_xml = {
    get_icons_texture = function(sec) return "ui\\ui_icon_equipment" end,
    -- the base's two forms: a table, or with `unpacked` the four corners
    get_item_axis = function(sec, grid, unpacked)
        if unpacked then return 0, 0, 100, 50 end
        return { x1 = 0, y1 = 0, x2 = 100, y2 = 50, w = 100, h = 50 }
    end,
}
utils_ui = { stats_table = { weapon = {
    accuracy = { index = 1, magnitude = 1, value_functor = { "ish_item_stats", "scale_100", "utils_ui", "prop_accuracry" } },
    fire_rate = { index = 4, magnitude = 1000, value_functor = { "utils_ui", "prop_rpm" } },
    ammo_mag_size = { index = 5, magnitude = 1 },
    speed = { index = 101, magnitude = 1000, value_functor = { "momopate_weaponstats", "get_weapon_bspeed" } },
    reliability = { index = 103, magnitude = 10000, value_functor = { "momopate_weaponstats", "get_weapon_reliability" } },
    recoil = { index = 104, magnitude = 1, value_functor = { "momopate_weaponstats", "get_weapon_recoil" } },
} } }
function utils_ui.prepare_stats_table() end
-- GAMMA's scaled rows; the stand-in hands any row but accuracy and handling to it
ish_item_stats = { scale_100 = function() return "scaled" end }
-- the outfit card as GAMMA sets it up (ish_item_stats), a few of its rows
local function row(index, name, functor, magnitude, unit, sign)
    return { index = index, name = name, value_functor = functor, magnitude = magnitude or 1, unit = unit or "st_perc",
             sign = sign ~= false, typ = "float" }
end
utils_ui.stats_table.outfit = {
    fire_wound_protection = row(10, "ui_inv_outfit_fire_wound_protection", { "grok_actor_damage_balancer", "get_outfit_value", "FireWound" }),
    apres_modifier = row(11, "ui_inv_ap_res", { "grok_actor_damage_balancer", "get_outfit_ap_res" }, 100, ""),
    burn_protection = row(20, "ui_inv_outfit_burn_protection", { "grok_actor_damage_balancer", "get_outfit_value", "Burn" }),
    shock_protection = row(30, "ui_inv_outfit_shock_protection", { "grok_actor_damage_balancer", "get_outfit_value", "Shock" }),
    radiation_protection = row(50, "ui_inv_outfit_radiation_protection", { "utils_item", "get_outfit_protection", "Radiation" },
        (100 / 0.055) / 1.82143),
    telepatic_protection = row(60, "ui_inv_outfit_telepatic_protection", { "grok_actor_damage_balancer", "get_outfit_value", "Telepatic" }),
    artefact_count = row(100, "ui_inv_outfit_artefact_count", { "utils_item", "get_outfit_belt_size" }, 1, "", false),
    additional_inventory_weight = row(110, "ui_inv_outfit_additional_weight",
        { "utils_item", "get_outfit_property", "additional_inventory_weight" }, 1, "st_kg"),
    speed_modifier = row(120, "ui_inv_outfit_speed", { "outfit_speed_mcm", "get_outfit_speed" }, 100, "%", false),
}
-- grok_actor_damage_balancer: get_adb_constants sets its adjuster and ini key; its card
-- functions need a live suit (without one they give the wrong values)
local ADB = { FireWound = { 0.80, "fire_wound_protection" }, Burn = { 1.00, "burn_protection" },
    Shock = { 0.102, "shock_protection" }, Telepatic = { 1.70, "telepatic_protection" } }
grok_actor_damage_balancer = {}
function grok_actor_damage_balancer.get_adb_constants(name)
    local a = ADB[name]
    grok_actor_damage_balancer.adjuster = a and a[1]
    grok_actor_damage_balancer.defense = a and a[2]
    grok_actor_damage_balancer.limiter = LIMIT
end
LIMIT = 0.65
-- the condition GAMMA keeps the player's guns at, and Weapon Parts Overhaul's MCM jam chance
grok_gun_condition_fixed = { cond = 0.83 }
JAM = 0.75
arti_jamming = { get_config = function(k) return k == "jamchance" and JAM or nil end }
function grok_actor_damage_balancer.get_outfit_value(obj, sec, name) return 999 end
function grok_actor_damage_balancer.get_outfit_ap_res(obj) return nil end
outfit_speed_mcm = { get_outfit_speed = function(obj, sec) return 1 end }
-- utils_item's section paths: radiation, belt slots and carry weight from the section alone
function utils_item.get_outfit_protection(obj, sec, name, def)
    return name == "Radiation" and tonumber(S[sec].radiation_protection or 0) or (def or 0)
end
function utils_item.get_outfit_belt_size(obj, sec) return tonumber(S[sec].artefact_count or 0) end
function utils_item.get_outfit_property(obj, sec, name, def)
    if name == "additional_inventory_weight" then return tonumber(S[sec].additional_inventory_weight or 0) end
    return def
end
-- utils_ui's, as the real ones (the HD Inventory Icons Framework's utils_ui.script, which GAMMA
-- loads): a row's value is its function's (or the section's value with its shipped upgrades),
-- nil for zero; its string that value times the magnitude, rounded up whatever its sign (no
-- tenths: 5.3 kg of carry weight reads 6), with a sign and the unit
function utils_ui.get_stats_value(obj, sec, gr, stat)
    local f = gr.value_functor
    local value = f and _G[f[1]] and _G[f[1]][f[2]] and _G[f[1]][f[2]](obj, sec, unpack(f, 3))
    if not value then value = utils_item.get_param(sec, nil, stat, gr.typ or "float", true) end
    return (value and value ~= 0) and value or nil
end
function utils_ui.get_stats_string_value(obj, sec, gr, stat)
    local value = utils_ui.get_stats_value(obj, sec, gr, stat)
    if not value then return nil end
    local v = math.ceil(value * gr.magnitude)
    local unit = gr.unit and gr.unit ~= "" and game.translate_string(gr.unit) or ""
    return ((gr.sign and v > 0) and "+" or "") .. v .. " " .. unit, value * gr.magnitude < 0
end
-- the inventory card's text for a row, as UIInfoItem:Update writes it: the same value times the
-- magnitude, carry weight to a tenth (x10, then /10), up from zero and down below it
function card_text(obj, sec, gr, stat)
    local value = utils_ui.get_stats_value(obj, sec, gr, stat)
    if not value then return nil end
    local v = value * gr.magnitude
    if stat == "additional_inventory_weight" then v = v * 10 end
    v = v >= 0 and math.ceil(v) or math.floor(v)
    if stat == "additional_inventory_weight" then v = v / 10 end
    local unit = gr.unit and gr.unit ~= "" and game.translate_string(gr.unit) or ""
    return ((gr.sign and v > 0) and "+" or "") .. v .. " " .. unit
end
"""

MUTANTS = {
    # a gun's maximum worked out for every question, as 1.8.4 did
    "max_rebuilt": ("    if not got then\n        got = pack(upgraded(sec, stat))", "    if true then\n        got = pack(upgraded(sec, stat))"),
    # the cache handing back the maximum twice, not the maximum and the value as it is
    "max_wrong_base": ("    return unpack(got, 1, got.n)", "    return got[1], got[1]"),
    "group_missing": ('"light", "medium", "heavy", "exo", "helmets" } },', '"light", "medium", "heavy", "exo" } },'),
    "tree_twice": ("                if x and not placed[el] then\n                    placed[el] = true\n",
                   "                if x then\n"),
    "armor_twice": ("        if not done[ps] then\n            done[ps] = true\n            add_upgrade(p, ps)\n        end\n",
                    "        add_upgrade(p, ps)\n"),
    "hit_power_field": ('    if key == "hit_power" then\n', "    if false then\n"),
    "variants": ("if parent and parent ~= sec then return nil end", "-- variants kept"),
    "armor_f32": ("        p[k] = f32(ini_sys:r_float_ex(sec, k) or 0)", "        p[k] = ini_sys:r_float_ex(sec, k) or 0"),
    "carry_double_add": ("    p.additional_inventory_weight = f32(p.additional_inventory_weight\n"
                         "        + f32(ini_sys:r_float_ex(ps, \"additional_inventory_weight\") or 0))",
                         "    p.additional_inventory_weight = p.additional_inventory_weight\n"
                         "        + (ini_sys:r_float_ex(ps, \"additional_inventory_weight\") or 0)"),
    "carry_base_double": ("    p.additional_inventory_weight = f32(ini_sys:r_float_ex(sec, \"additional_inventory_weight\") or 0)",
                          "    p.additional_inventory_weight = ini_sys:r_float_ex(sec, \"additional_inventory_weight\") or 0"),
    "carry_whole": ("        local v = p.additional_inventory_weight * 10\n"
                    "        return (v >= 0 and math.ceil(v) or math.floor(v)) / 10",
                    "        local v = p.additional_inventory_weight\n"
                    "        return (v >= 0 and math.ceil(v) or math.floor(v))"),
    "no_carry_standin": ("    get_outfit_property = \"standin_outfit_property\",\n", ""),
    "carry_standin_section": ("        local v = armor_params(sec).additional_inventory_weight\n",
                              "        local v = utils_item.get_outfit_property(obj, sec, name, def)\n"),
    "armor_light_burn": ("        v = p.light_burn", "        v = p.burn_protection"),
    "armor_head": ('p = { sec = sec, bone = is_helmet(sec) and "bip01_head" or "bip01_spine" }',
                   'p = { sec = sec, bone = "bip01_spine" }'),
    "armor_default_bone": ('ini_sys:r_string_ex(profile, bone) or ini_sys:r_string_ex(profile, "default")',
                           "ini_sys:r_string_ex(profile, bone)"),
    "armor_path_opens": ("                    sum = sum + n\n", ""),
    "armor_path_fixed": ("(not fixed or el == fixed)", "true"),
    "armor_installed": ("        if ps and ini_sys:section_exist(ps) then add_upgrade(p, ps) end", "        -- shipped upgrades left out"),
    "armor_by_repair": ('return is_helmet(sec) and "helmets" or ARMOR_REPAIR[ini_sys:r_string_ex(sec, "repair_type") or ""]\n            or ARMOR_KIND[kind]',
                        'return is_helmet(sec) and "helmets" or ARMOR_KIND[kind]'),
    "armor_template": ("        if not (kind and ARMOR_KIND[kind]) then return nil end\n", ""),
    "armor_signature": ("    for _, k in ipairs(PROTECTIONS) do\n        t[#t + 1] = string.format(\"%.6g\", p[k])\n    end\n", ""),
    "armor_taggers": ('label(g.name, vars, ARMOR[g.cat] and ARMOR_TAGGERS or (g.cat == "ammo" and AMMO_TAGGERS) or TAGGERS)',
                      'label(g.name, vars, (g.cat == "ammo" and AMMO_TAGGERS) or TAGGERS)'),
    "armor_ap_res": ('    return 1 - (ini_sys:r_float_ex(sec, "hit_fraction_actor") or 1)', "    return nil"),
    "armor_speed": ("    return speeds[sec] or 1", "    return 1"),
    "armor_risk": ("    if is_armor(sec) then return out end\n    local p = params(sec)", "    local p = params(sec)"),
    "armor_card": ("    if is_armor(sec) then return true end\n", ""),
    "armor_functor_args": ('g.value_functor = { "arsenal_data", alt, unpack(f, 3) }', 'g.value_functor = { "arsenal_data", alt }'),
    "armor_radiation": ('    get_outfit_protection = "standin_outfit_protection",\n', ""),
    "worn_sum": ("wearing[e][f][r] = (wearing[e][f][r] or 0) + n", "wearing[e][f][r] = n"),
    "worn_once": ("if e and not seen[e] then", "if e then"),
    "worn_faction": ("        if not (f and FACTION_AT[f]) then return end\n        total[f] = total[f] or {}",
                     "        total[f] = total[f] or {}"),
    "drop_rare": ("if type(rare) == \"table\" and rare[sec] then chance = chance * RARE end", "-- no rare roll"),
    "kept_wrapper": ("    local vd = odm and odm.ValidateDrop\n", "    local vd = nil\n"),
    "kept_mode": ('            if name == "outfit_drops" then return 3 end\n', ""),
    "kept_restore": ("        math.random, gd.get_eco_factor = real_random, real_eco\n", ""),
    "kept_cutoff": ("        share = lo / 100\n", "        share = (lo + 1) / 100\n"),
    "kept_cache": ("    local known = kept_by_vd[vd]\n", "    local known = kept_by_vd[next(kept_by_vd) or vd]\n"),
    "kept_unused": ("        chance = chance * kept\n", ""),
    "drop_mode": ("    if mode ~= 2 and mode ~= 3 then return { off = true } end\n", ""),
    "drop_gate": ("rank = need > 0 and math.ceil(need) or nil", "rank = nil"),
    "drop_novice": ('rt = (rt == "outfit_novice" and "outfit_light") or (rt == "outfit" and "outfit_medium") or rt', "rt = rt"),
    "rank_bound": ("if not top or value < top then return r[i] end", "if not top or value <= top then return r[i] end"),
    "exchange_givers": ("for _, name in ipairs(#who > 0 and x.tables or {}) do", "for _, name in ipairs(x.tables) do"),
    "up_sell_filter": ("(tonumber(v[1]) or 0) > 0 and (tonumber(v[2]) or 0) > 0 and not hidden(x.k)", "(tonumber(v[1]) or 0) > 0 and (tonumber(v[2]) or 0) > 0"),
    "up_count": ("(tonumber(v[1]) or 0) > 0 and (tonumber(v[2]) or 0) > 0 and not hidden(x.k)", "(tonumber(v[2]) or 0) > 0 and not hidden(x.k)"),
    # an item hidden for some of his customers only, or listed with a value
    "up_sell_some": ("h = h and ini:line_exist(s, k) and", "h = ini:line_exist(s, k) and"),
    "up_sell_any": ("                    local h = #hides > 0\n", "                    local h = #hides > 0\n"
                    "                    for _, s in ipairs(hides) do if ini:line_exist(s, k) then hid[k] = true return true end end\n"),
    "up_sell_value": ('h = h and ini:line_exist(s, k) and (ini:r_string_ex(s, k) or ""):match("^%s*$") ~= nil', "h = h and ini:line_exist(s, k)"),
    "up_sell_none": ("local h = #hides > 0", "local h = true"),
    "up_story": ('mark_up(l.k, "story", n ~= "" and n or nil)', "-- no story gear"),
    "up_corpse_count": ("if (tonumber(fields(x.v, \",\")[1]) or 0) > 0 and (most[x.k] or 0) >= 1\n",
                        "if (tonumber(fields(x.v, \",\")[1]) or 0) > 0\n"),
    "up_random_reward": ('"reward_item%(([^%)]*)%)", "reward_random_item%(([^%)]*)%)"', '"reward_item%(([^%)]*)%)"'),
    "up_spy": ('                    mark_up((x.v or ""):match("^%s*([%w_%.%-]+)"), "task")\n', ""),
    "up_guards": ('if type(g) == "table" and type(g[1]) == "string" then mark_up(g[1], "task") end', "-- no guards"),
    "up_home": ('if type(s) == "string" then mark_up(s, "homestead") end', "-- no Homestead"),
    "up_gifts": ('        mark_up(g, "gift")\n', ""),
    "up_craft": ('if n == 6 or n == 8 or n == 10 then mark_up(x.k:sub(3), "craft") end', "-- no crafting"),
    # the workshop's recipes as 1.8.5 read them: x_ keys only, any field count, every section
    "craft_x_only": ('mark_up(x.k:sub(3), "craft")', 'mark_up(x.k:match("^x_(.+)$"), "craft")'),
    "craft_fields": ("if n == 6 or n == 8 or n == 10 then", "if true then"),
    "craft_every_page": ("while craft and craft:section_exist(tostring(page)) do", "while craft and page < 5 do"),
    # a built-in suppressor's jam left out, taken unrounded, or without its floor of 1
    "jam_suppressor": ('        if status(sec, "silencer_status") == 1 then\n'
                       '            local sp = ini_sys:r_float_ex(sec, "misfire_start_prob") or 0.003',
                       '        if false then\n'
                       '            local sp = ini_sys:r_float_ex(sec, "misfire_start_prob") or 0.003'),
    "jam_suppressor_roll": ("(1 - math.max(0, math.min(1000, math.floor(sj))) / 1000)", "(1 - sj / 1000)"),
    "jam_suppressor_small": ("local sj = sp < 0.002 and 1 or sp * 330", "local sj = sp * 330"),
    # a loadout line's mount chances: every mount may come, a line's own chance or the economy's
    # default left unread
    "mount_chance_zero": ("if chance and chance <= 0 then bits = bits - c[1] end", "-- every mount may come"),
    "mount_chance_line": ("            local chance = tonumber(f[c[2]])\n", "            local chance = nil\n"),
    "mount_chance_default": ("                chance = d and (tonumber(d) or c[4])\n", "                chance = nil\n"),
    # the carry-weight tag through get_stats_string_value, a whole kilo
    "carry_tag_whole": ('        if stat == "additional_inventory_weight" then\n            -- carry weight as the card',
                        '        if false then\n            -- carry weight as the card'),
    # reset() keeping the guns' maxima
    "reset_max": ("    trees, elements, group_els, mounts, worn_rounds, max_of = {}, {}, {}, {}, {}, {}",
                  "    trees, elements, group_els, mounts, worn_rounds = {}, {}, {}, {}, {}"),
    # what an upgrade opens, a group holds, or a change section mounts, kept over a reset
    "reset_elements": ("    trees, elements, group_els, mounts, worn_rounds, max_of = {}, {}, {}, {}, {}, {}",
                       "    trees, group_els, mounts, worn_rounds, max_of = {}, {}, {}, {}, {}"),
    "reset_groups": ("    trees, elements, group_els, mounts, worn_rounds, max_of = {}, {}, {}, {}, {}, {}",
                     "    trees, elements, mounts, worn_rounds, max_of = {}, {}, {}, {}, {}"),
    "reset_mounts": ("    trees, elements, group_els, mounts, worn_rounds, max_of = {}, {}, {}, {}, {}, {}",
                     "    trees, elements, group_els, worn_rounds, max_of = {}, {}, {}, {}, {}"),
    "reset_rolls": ("carried, npc_attach, mounted, rolls = {}, {}, {}, {}", "carried, npc_attach, mounted, rolls = {}, {}, {}, rolls or {}"),
    # the configs read over again: a second walk, sections without an icon, each upgrade for each
    # gun, each loadout line's gun for each rank, a trader's whole hide list
    "walk_twice": ("    local gear = gather_gear()\n", "    local gear = gather_gear()\n    gear = gather_gear()\n"),
    "walk_no_icon": ('    if not ini_sys:r_float_ex(sec, "inv_grid_x") then return nil end\n    local kind = ini_sys:r_string_ex(sec, "kind")\n',
                     '    local kind = ini_sys:r_string_ex(sec, "kind")\n    if not ini_sys:r_float_ex(sec, "inv_grid_x") then return nil end\n'),
    "element_again": ("        elements[el] = x\n", ""),
    "group_again": ("        group_els[g] = out\n    end\n    return group_els[g]", "        return out\n    end\n    return group_els[g]"),
    "mounts_again": ("    if not mounts[ps] then", "    if true then"),
    "rolls_again": ("    if rolls[key] then return", "    if false then return"),
    "hide_list_read": ("            local function hidden(k)\n", "            for _, s in ipairs(hides) do lines(ini, s) end\n            local function hidden(k)\n"),
    # what a fighter's gun may come with, kept for the gun or the line's wish alone
    "rolls_by_gun": ('local key = s .. "|" .. bits', "local key = s"),
    "rolls_by_bits": ('local key = s .. "|" .. bits', "local key = bits"),
    # a round judged as the walk meets it, before the guns after it are known; no round judged
    "rounds_early": ("        if later then return nil, true end\n", ""),
    "rounds_unjudged": ("        if not cat then ok, cat = pcall(category_of, g[1]) end\n", ""),
    # an upgrade's next groups, or its property, lost on the way through what is kept of it
    "element_effects": ('for g in each_of(el, "effects") do x.effects[#x.effects + 1] = g end', ""),
    "element_prop": ('x.ps, x.prop = ps, ini_sys:r_string_ex(el, "property") or ""', "x.ps = ps"),
    # a scoped combination's own inv_weight, 3DSS left out; 3DSS without the upgrades' weight
    "weight_3dss": ("        if sw then\n            local up = 0", "        if false then\n            local up = 0"),
    "weight_3dss_upgrades": ('                up = up + (ps and ini_sys:r_float_ex(ps, "inv_weight") or 0)',
                             "                up = up"),
    "addon_bits": ("local n = bit.band(bits, m[1]) ~= 0 and status(s, m[2]) == 2", "local n = status(s, m[2]) == 2"),
    "addon_blacklist": ("if not black[k] and not (per_gun[s] and per_gun[s][k]) and ini_sys:section_exist(combo) then",
                        "if ini_sys:section_exist(combo) then"),
    "addon_kit_stays": ("                if p and p ~= combo then", "                if true then"),
    "addon_stash": ("            if n then addon_ok[n] = true end\n", ""),
    "reach_kit": ("local m = addon_ok[k] and variant_of(s .. \"_\" .. k)", "local m = variant_of(s .. \"_\" .. k)"),
    "reach_nimble": ("if m and reach[m] then add(entry_for(t.gives)) end", "if m then add(entry_for(t.gives)) end"),
    "reach_exchange": ("            if #givers(x.dialog) > 0 then\n", "            if true then\n"),
    "reach_drops_off": ("and not (armor_drop(e.sec) or {}).off", ""),
    "reach_rolled": ("        for combo, base in pairs(rolled) do", "        for combo, base in pairs({}) do"),
    "gear_turns_up": ("if r and next(r) and not ATTACHMENTS[e.cat] and obtainable(e.sec)\n"
                      "                and not (src[2] and (armor_drop(e.sec) or {}).off) then",
                      "if r and next(r) and not ATTACHMENTS[e.cat] then"),
    "gear_worn": ("    for _, src in ipairs({ { carried, false }, { worn, true } }) do", "    for _, src in ipairs({ { carried, false } }) do"),
    "special_carried": ("        if #c.ranks > 0 then return false end\n    end\n    for _, c in ipairs(ARMOR[e.cat]",
                        "    end\n    for _, c in ipairs(ARMOR[e.cat]"),
    "special_stash": ("    return not stashable(e.sec)\nend", "    return true\nend"),
    "kit_faction": ("            if k.faction == f then", "            if true then"),
    "exchange_exists": ("if v == true and ini_sys:section_exist(s) then", "if v == true then"),
    "exchange_model": ("if entry_for(s) == e then mine = true end", "if s == sec then mine = true end"),
    "grenades": ("not ini_sys:r_string_ex(sec, \"weapon_class\")", "false"),
    "mp": ('if SKIP[sec] or sec:find("^mp_") or', "if SKIP[sec] or"),
    "untranslated": ("return (s ~= key) and s or nil", "return s"),
    "standin": ("gr = live and gr or standin_row(gr, standin)", "gr = gr"),
    "order": ("table.sort(by_cat[c], by_name)", "-- unsorted"),
    "speed": ("bs = bs * 0.70", "bs = bs * 0.75"),
    "worn": ('if not (worn_round(r) or HIDDEN_ROUNDS[r]) then', "if true then"),
    "dedupe": ("if n and not seen[n] then\n                seen[n] = true\n                out[#out + 1] = n",
               "if n then\n                seen[n] = true\n                out[#out + 1] = n"),
    "nimble_dedupe": ("if n and not seen[n] then\n                        seen[n] = true\n                        names",
                      "if n then\n                        seen[n] = true\n                        names"),
    "collapse": ("sg = okS and sg or sec", "sg = sec"),
    "shortest": ("table.sort(secs, shorter)", "table.sort(secs, function(a, b) return shorter(b, a) end)"),
    "tags": ('label(g.name, vars, ARMOR[g.cat] and ARMOR_TAGGERS or (g.cat == "ammo" and AMMO_TAGGERS) or TAGGERS)',
             "-- no labels"),
    "variant_order": ("table.sort(vars, by_name)", "-- as found"),
    "unknown": ("if not ok or v == nil then", 'v = v or "" if not ok then'),
    "caliber_digit": ('if w:find("%d") then return w end', "-- any word"),
    "number": ('e.name = string.format("%s [%d]", base[e], nth[base[e]])', "e.name = base[e]"),
    "animation": ('sec:find("^animation_")', "false"),
    "knife_card": ('not IsItem("fake_ammo_wpn", sec)', "true"),
    "shipped": ('local ok, v = pcall(utils_item.get_param, sec, nil, k, "float", true)', "local ok, v = false, nil"),
    "d2r_folded": ("    return f32(f32(f32(v) * f32(math.pi)) / 180)", "    return f32(f32(v) * f32(math.pi / 180))"),
    "d2r_double": ("    return f32(f32(f32(v) * f32(math.pi)) / 180)", "    return v * math.pi / 180"),
    "pdm_double": ("    if d then p.PDM_disp_base = f32(p.PDM_disp_base + f32(d)) end",
                   "    if d then p.PDM_disp_base = p.PDM_disp_base + d end"),
    "rad_double": ("    if d then p.rad = f32(p.rad + deg2rad32(d)) end", "    if d then p.rad = p.rad + d * math.pi / 180 end"),
    "no_shipped_engine": ("    for _, ps in ipairs(shipped(sec)) do\n        add_engine(p, ps)\n    end\n", ""),
    "change_skips_engine": ("    add_engine(p, ps)\n    local ammo", "    local ammo"),
    "change_skips_sums": ("            if d then p[k] = p[k] + d end", "            if d then p[k] = d end"),
    "no_ammo_change": ("    if ammo then p.ammo = ammo end\n", ""),
    "speed_ignores_new_ammo": ("    ammo = ammo or p.ammo or first_ammo(p.sec)", "    ammo = ammo or first_ammo(p.sec)"),
    "recoil_no_floor": ("    if #s == 0 or zcd == 0 then return nil end", "    if #s == 0 or zcd <= 0 then return nil end"),
    "recoil_zero": ("    if #s == 0 or zcd == 0 then return nil end", "    if #s == 0 then return nil end"),
    "accuracy_capped": ("        return math.floor(above0((p.fire_dispersion_base - 1.5) / (0 - 1.5)) * 100)",
                        "        return math.min(100, math.floor(above0((p.fire_dispersion_base - 1.5) / (0 - 1.5)) * 100))"),
    "reliability_capped": ("        return math.ceil((1.0 - p.condition_shot_dec - 0.99) * 10000)",
                           "        return math.min(100, math.ceil((1.0 - p.condition_shot_dec - 0.99) * 10000))"),
    "handling_capped": ("        return math.floor((above0((p.PDM_disp_base - 2.1) / (0 - 2.1))\n"
                        "            + above0((p.control_inertion_factor - 3) / (1 - 3))) / 2 * 100)\n",
                        "        return math.min(100, math.floor((above0((p.PDM_disp_base - 2.1) / (0 - 2.1))\n"
                        "            + above0((p.control_inertion_factor - 3) / (1 - 3))) / 2 * 100))\n"),
    "standin_accuracy_own": ('    if func == "prop_accuracry" then return CARD.accuracy(params(sec)) end\n', ""),
    "standin_handling_own": ('    if func == "prop_handling" then return CARD.handling(params(sec)) end\n', ""),
    "no_standin_entry": ('    scale_100 = "standin_scale_100",\n', ""),
    "max_no_change": ("            add_change(q, ps)\n            local v = f(q)", "            local v = f(q)"),
    "no_effects": ("queue[#queue + 1] = nxt", "-- not followed"),
    "calibre": ("if not calibre(u) then opts[#opts + 1] = u.ps end", "opts[#opts + 1] = u.ps"),
    "installed_group": ("if not g.fixed then", "if true then"),
    "mounts": ("            if mt.sil then", "            if false then"),
    "mounts_gl": ("            if mt.gl then", "            if false then"),
    "mount_flag": ("s.upgrade = not u.installed", "s.upgrade = false"),
    "options_calibre": ("                if calibre(u) then", "                if false then"),
    "options_modes": ('local fm = ini_sys:r_string_ex(u.ps, "fire_modes")', "local fm = nil"),
    "worse": ("if v and v > cur then", "if v then"),
    "kits": ("if v or (cname and cname ~= own) then", "if false then"),
    "scopes_sect": ('scope(ini_sys:r_string_ex(ss, "scope_name"))', "-- scopes_sect left out"),
    "parts_parent": ('local key = ini_sys:r_string_ex(sec, "parent_section") or sec', "local key = sec"),
    "lasers": ('if not own_laser and ini_sys:r_string_ex(combo, "laser_status") == "true" then', "if false then"),
    "laser_own": ('if not own_laser and ini_sys:r_string_ex(combo, "laser_status") == "true" then',
                  'if ini_sys:r_string_ex(combo, "laser_status") == "true" then'),
    "laser_builtin": ("    out.builtin.laser = own_laser\n", ""),
    "cosmetic": ("if not (v and v == variant_of(sec)) then", "if true then"),
    "kg_raw": ("return math.floor(x * 100 + 0.5) / 100", "return x"),
    "mags_sort": ("    table.sort(out, function(a, b)\n        if a.rounds ~= b.rounds", "    local _ = (function(a, b)\n        if a.rounds ~= b.rounds"),
    "mags_guard": ("    if not magazine_binder then return out end\n", ""),
    "nimble_guard": ("    if not NimbleTrade then return out end\n", ""),
    "nimble_variant": ("return s == sec or (mine ~= nil and variant_of(s) == mine)", "return true"),
    "kit_variant": ("if v or (cname and cname ~= own) then", "if cname and cname ~= own then"),
    "carry_missing": ('if f[1] ~= "" and ini_sys:section_exist(f[1]) then', 'if f[1] ~= "" then'),
    "carry_weight": ("local w = tonumber(f[4]) or 10", "local w = tonumber(f[4]) or 1"),
    "carry_faction": ('l = ini:section_exist(f) and f or "default"', 'l = "default"'),
    "carry_named": ('for _, l in ipairs(lines(ini, "loadouts_per_name")) do', "for _, l in ipairs({}) do"),
    "carry_special": ('            add(l.v, f, RANK_AT[r] and r or "special")',
                      "            if RANK_AT[r] then add(l.v, f, r) end"),
    "carry_order": ("if a.best ~= b.best then return a.best > b.best end\n        return FACTION_AT[a.faction]",
                    "if a.best ~= b.best then return a.best < b.best end\n        return FACTION_AT[a.faction]"),
    "stash_rare": ('stash_types = { common = stash_settings(ini, "common"), rare = stash_settings(ini, "rare") }',
                   'stash_types = { common = stash_settings(ini, "common"), rare = stash_settings(ini, "common") }'),
    "stash_ceil": ("tier = math.max(1, math.min(5, math.ceil(tier - (max_uses - uses) / 2)))",
                   "tier = math.max(1, math.min(5, math.floor(tier - (max_uses - uses) / 2)))"),
    "stash_uses": ("math.ceil(tier - (max_uses - uses) / 2)", "math.ceil(tier)"),
    "stash_multi": ('local base, uses = l.k:match("^(.*)__(%d)")', "local base, uses = nil, nil"),
    "stash_blacklist": ('if type(list) == "table" and #list > 0 and not (type(skip) == "table" and skip[lvl]) then',
                        'if type(list) == "table" and #list > 0 then'),
    "stash_eco": ("if tonumber(x) == eco then barred = true end", "-- not barred"),
    "stash_price": ("if cost > 1 and kind and tier then", "if kind and tier then"),
    "stash_never": ("if tv and k.chance and k.chance * (tv.cm or 1) > 1 then",
                    "if tv and k.chance and k.chance * (tv.cm or 1) > 0 then"),
    "stash_rebuild": ("if not stashed or stashed_eco ~= eco then", "if not stashed then"),
    "stash_sort": ("if a.common ~= b.common then return a.common > b.common end",
                   "if a.common ~= b.common then return a.common < b.common end"),
    "stash_limit": ("for i = #out, STASH_LEVELS + 1, -1 do", "for i = #out, 99, -1 do"),
    "stash_guard": ("    if not (ini and tiers) then return end\n", ""),
    "stash_roll": ("return math.max(0, math.min(100, math.ceil(x) - 1)) / 100",
                   "return math.max(0, math.min(100, math.ceil(x))) / 100"),
    "stash_half": ("+ 0.5 + v / (2 * m * m)", "+ v / (2 * m * m)"),
    "stash_var": ("+ 0.5 + v / (2 * m * m)", "+ 0.5"),
    "stash_rag": ("(rag and 200 or 0)", "0"),
    "stash_pool": ("q = q + f[x.tier] * roll(k.chance * (tv.cm or 1)) / n",
                   "q = q + f[x.tier] * roll(k.chance * (tv.cm or 1))"),
    "stash_model": ("local mine = stash_at[e] or {}", "local mine = { (stash_at[e] or {})[1] }"),
    "stash_cache": ('local key = name .. "|" .. lvl .. "|" .. tostring(rag)', 'local key = name .. "|" .. lvl'),
    "stash_weight": ("(st.min + st.max) / 2", "st.max"),
    "stash_spend": ("local c = k.weight * (tv.wm or 1)", "local c = k.weight"),
    "ammo_worn": ("if not (fired_set and fired_set[sec]) or worn_round(sec) or", "if not (fired_set and fired_set[sec]) or"),
    "ammo_fired": ("if not (fired_set and fired_set[sec]) or worn_round(sec) or", "if worn_round(sec) or"),
    "ammo_knife": ('if cat ~= "melee" and not ARMOR[cat] then', "if not ARMOR[cat] then"),
    "ammo_device": ("        elseif cat then\n            gear[#gear + 1] = { sec, cat }\n            if cat", "        else\n            if cat then gear[#gear + 1] = { sec, cat } end\n            if cat"),
    "ammo_hidden": ("or worn_round(sec) or HIDDEN_ROUNDS[sec] then return nil end", "or worn_round(sec) then return nil end"),
    "rounds_hidden": ("and not worn_round(a) and not HIDDEN_ROUNDS[a] and", "and not worn_round(a) and"),
    "names_hidden": ('if not (worn_round(r) or HIDDEN_ROUNDS[r]) then', 'if not worn_round(r) then'),
    "damage_decimal": ("return math.floor(above0(hp / 1.5) * 100 + 1e-6)", "return math.floor(above0(hp / 1.5) * 100)"),
    "ammo_launcher": ('for a in (ini_sys:r_string_ex(sec, "grenade_class") or ""):gmatch("[^,%s]+") do fired_set[a] = true end',
                      "-- no grenades"),
    "worn_fresh": ("v = by_var[fresh_round(sec)]", "v = nil"),
    "worn_only_ammo": ('if v and v.entry.cat ~= "ammo" then v = nil end', "-- any category"),
    "ammo_tag_ap": ('function(sec) return tag("st_arsenal_tag_ap", tostring(ap_of(sec))) end,', 'function(sec) return "" end,'),
    "ap_scale": ('return math.floor((ini_sys:r_float_ex(ammo, "k_ap") or 0) * 1000 + 0.5)',
                 'return math.floor((ini_sys:r_float_ex(ammo, "k_ap") or 0) * 100 + 0.5)'),
    "rounds_worn": ("if not seen[a] and not worn_round(a) and", "if not seen[a] and"),
    "rounds_damage": ("damage = hit_damage(sec, a)", "damage = hit_damage(sec, nil)"),
    "rounds_speed": ("speed = math.ceil(bspeed(p, a) * 1000)", "speed = math.ceil(bspeed(p) * 1000)"),
    "rounds_pellets": ('local pellets = math.floor(ini_sys:r_float_ex(a, "buck_shot") or 1)', "local pellets = 1"),
    "kept_formula": ("return 1 / (1 + d / 200 * (air * 0.5 / (1 - air + 0.1)))",
                     "return 1 / (1 + d / 100 * (air * 0.5 / (1 - air + 0.1)))"),
    "kept_default": ('local air = ini_sys:r_float_ex(ammo, "k_air_resistance") or 0.05',
                     'local air = ini_sys:r_float_ex(ammo, "k_air_resistance") or 1'),
    "kept_guard": ("    if 1 - air + 0.1 <= 0 then return nil end\n", ""),
    "stats_bullet": ("    if is_bullet(sec) then\n        out.speed", "    if true then\n        out.speed"),
    "bullet_class": ('return c == "AMMO" or c == "AMMO_S"', 'return c == "AMMO"'),
    "fired_gl": ('for _, g in ipairs(list_of(s, "grenade_class")) do rounds[#rounds + 1] = g end', "-- no grenades"),
    "fired_order": ("if a.cat ~= b.cat then return order[a.cat] < order[b.cat] end\n                return by_name(a, b)",
                    "if a.cat ~= b.cat then return order[a.cat] < order[b.cat] end\n                return by_name(b, a)"),
    "fired_dupes": ("if not seen[m][e] then", "if true then"),
    "hit_power": ('    return value(sec, "hit_power")\nend', "    return 1\nend"),
    "jam_lock": ("    if not lock then return nil end\n", ""),
    "jam_engine_off": ("if c <= s_cond then", "if true then"),
    "jam_engine_formula": ("local p = (c < e_cond) and e_prob or (s_prob + (s_cond - c) * (e_prob - s_prob) / span)",
                           "local p = s_prob"),
    "jam_band": ('local jc = 30 * (ini_sys:r_float_ex(sec, "condition_shot_dec") or 0.0008) * 666 * j',
                 'local jc = 60 * (ini_sys:r_float_ex(sec, "condition_shot_dec") or 0.0008) * 666 * j'),
    "jam_cond": ("if c < 1 then jc = jc * (1 + ((1.0 - c) / 0.7 - 0.05)) end", "-- no condition factor"),
    "jam_floor": ("out.worn = math.max(0, math.min(1000, math.floor(jc))) / 1000", "out.worn = jc / 1000"),
    "jam_both_sum": ("out.both = 1 - (1 - out.base) * (1 - out.worn)", "out.both = out.base + out.worn"),
    "jam_parts": ('if parts and j and parts:r_string_ex("con_parts_list", base) then', "if parts and j then"),
    "jam_config": ("j = ok and tonumber(j)", "j = 0.75"),
    "tier_number": ('local tier = tonumber(en.sec:match("_(%d+)$")) or 1', "local tier = 1"),
    "tier_min": ("tier = math.min(t and t.tier or tier, tier)", "tier = math.max(t and t.tier or tier, tier)"),
    "need_any": ("need = any_unlock(t and t.need, need) }", "need = need }"),
    "any_least": ("u[k] = (a[k] and b[k]) and math.min(a[k], b[k]) or a[k] or b[k]", "u[k] = a[k] or b[k]"),
    "unlock_none": ('if cond:match("^%s*$") then return false end', 'if cond:match("^%s*$") then return {} end'),
    "unlock_heavy": ('if cond:find("=heavy_pockets_functor", 1, true) then', "if false then"),
    "unlock_kits": ('local kits = cond:match("=toolkit_task_done%(%s*(%d+)")', "local kits = nil"),
    "unlock_drugkit": ('if cond:find("=drugkit_task_done", 1, true) then', "if false then"),
    "unlock_story": ("    if terms > known then u.story = true end\n", ""),
    "trades_generic": ("if TRADES[cfg] or #names == 0 then", "if #names == 0 then"),
    "sold_sort": ("if a.tier ~= b.tier then return a.tier < b.tier end", "if a.tier ~= b.tier then return a.tier > b.tier end"),
    "sold_best": ("if not best[cfg] or t.tier < best[cfg].tier then best[cfg] = t end", "best[cfg] = t"),
    "body_count": ('if (n or 0) > 0 then mark_up(as_found(a), "corpse") end', 'mark_up(as_found(a), "corpse")'),
    "body_fresh": ('if (n or 0) > 0 then mark_up(as_found(a), "corpse") end', 'if (n or 0) > 0 then mark_up(a, "corpse") end'),
    "body_swap": ("for _, alt in ipairs(ROUND_SWAP[as_found(a)] or {}) do", "for _, alt in ipairs({}) do"),
    "body_grenade": ("body_round(g, most[g] or 2)", "body_round(g, most[g])"),
    "fix_ignored": ("    fix = type(fix) == \"table\" and fix.vendor_checking\n", "    fix = false\n"),
    "fix_always": ("    fix = type(fix) == \"table\" and fix.vendor_checking\n", "    fix = type(fix) == \"table\"\n"),
    "fix_no_armor": ("(fix and carded(x.k))", "(fix and not is_armor(x.k) and carded(x.k))"),
    "fix_no_guns": ("(fix and carded(x.k))", "(fix and is_armor(x.k))"),
    "fix_knives": ("(fix and carded(x.k))", '(fix and (carded(x.k) or ini_sys:r_string_ex(x.k, "ammo_class") ~= nil))'),
    "body_own_roll": ('local own_roll = death_manager and type(death_manager.try_spawn_grenades) == "function"',
                      "local own_roll = false"),
    "body_own_guns": ("if not own_roll and (ini_sys", "if (ini_sys"),
    "body_own_mix": ('for _, r in ipairs(g == "mix" and MIX or { g }) do', "for _, r in ipairs({ g }) do"),
    "body_own_hidden": ('type(by_comm) == "table" and by_comm or { "mix" }', 'type(by_comm) == "table" and by_comm or {}'),
    "body_list_skip": ("\n                            and not is_round(x.k) then", " then"),
    "body_list_grenades": ('box[s] = is_bullet(s) or ini_sys:r_bool_ex(s, "grenade_ammo") or false', "box[s] = is_bullet(s) or false"),
    "pen_tie": ("if class >= ap then", "if class > ap then"),
    "pen_class": ('local class = math.ceil((1 - (ini_sys:r_float_ex(sec, "hit_fraction_actor") or 1)) * 1 * 100) / 100',
                  'local class = math.floor((1 - (ini_sys:r_float_ex(sec, "hit_fraction_actor") or 1)) * 1 * 100) / 100'),
    "pen_adjuster": ("local prot = math.ceil(p.armor * 1 * (adj or 0.80) * 100) / 100",
                     "local prot = math.ceil(p.armor * 1 * 100) / 100"),
    "pen_limit": ("local total = math.min(limit, math.ceil(prot * 100) / 100)", "local total = math.ceil(prot * 100) / 100"),
    "pen_limiter": ("local limit = tonumber(g and g.limiter) or 0.65", "local limit = 0.65"),
    "pen_premitigation": ("stopped = (1 - 0.40) * (1 - total)", "stopped = 1 - total"),
    "pen_obtainable": ("if is_bullet(r) and obtainable(r) then", "if is_bullet(r) then"),
    "pen_bullet": ("if is_bullet(r) and obtainable(r) then", "if obtainable(r) then"),
    "pen_holds": ("if not out.holds or ap > out.holds.k", "if not out.holds or ap < out.holds.k"),
    "pen_fails": ("elseif not out.fails or ap < out.fails.k", "elseif not out.fails or ap > out.fails.k"),
    "pen_ap": ('local ap = (ini_sys:r_float_ex(r, "k_ap") or 0) * 10', 'local ap = (ini_sys:r_float_ex(r, "k_ap") or 0) * 100'),
    "special_ammo": ('if not (e and e.cat ~= "ammo" and not ATTACHMENTS[e.cat] and obtainable(e.sec)) then return false end',
                     "if not (e and not ATTACHMENTS[e.cat] and obtainable(e.sec)) then return false end"),
    # what goes on the guns
    "addon_none": ("    for _, s in ipairs(gather_addons()) do\n", "    for _, s in ipairs({}) do\n"),
    "addon_icon": ('translated(ini_sys:r_string_ex(s, "inv_name")) and ini_sys:r_float_ex(s, "inv_grid_x") then',
                   'translated(ini_sys:r_string_ex(s, "inv_name")) then'),
    "addon_twice": ("if not by_var[s] and translated", "if translated"),
    "addon_majority": ("            if n > most then\n                addon_cat[s], most = cat, n",
                       "            if n >= most then\n                addon_cat[s], most = cat, n"),
    "addon_tie": ('local CAT_ORDER = { "accessories", "scopes", "suppressors" }',
                  'local CAT_ORDER = { "scopes", "accessories", "suppressors" }'),
    "addon_any_accessory": ('                                local cat = ADDON_CAT[kind]\n',
                            '                                local cat = (addon_cat[it.sec] == "accessories") and "accessories"'
                            ' or ADDON_CAT[kind]\n                                addon_cat[it.sec] = cat\n'),
    "addon_up_members": ("                if addon_ok[s] then return true end", "                if addon_ok[e.sec] then return true end"),
    "reach_addon": (" or (ATTACHMENTS[c] and addon_up(e)) then", " then"),
    "gear_attachment": ("if r and next(r) and not ATTACHMENTS[e.cat] and obtainable(e.sec)\n",
                        "if r and next(r) and obtainable(e.sec)\n"),
    "special_attachment": ('if not (e and e.cat ~= "ammo" and not ATTACHMENTS[e.cat] and obtainable(e.sec)) then',
                           'if not (e and e.cat ~= "ammo" and obtainable(e.sec)) then'),
    "fits_dedupe": ("                if not seen[k] then\n                    seen[k] = true\n                    out[#out + 1] = f",
                    "                if true then\n                    seen[k] = true\n                    out[#out + 1] = f"),
    "fits_order": ("        if a.e.cat ~= b.e.cat then return (at[a.e.cat] or 99) < (at[b.e.cat] or 99) end\n", ""),
    "fits_variants": ("    for _, v in ipairs(e.variants) do\n        for _, s in ipairs(v.members) do\n"
                      "            for _, f in ipairs(fits_of[s] or {}) do",
                      "    for _, v in ipairs({ e.variants[1] }) do\n        for _, s in ipairs(v.members) do\n"
                      "            for _, f in ipairs(fits_of[s] or {}) do"),
    "fits_not_addon": ("    if not (e and ATTACHMENTS[e.cat]) then return {} end\n    local out, seen = {}, {}",
                       "    if not e then return {} end\n    local out, seen = {}, {}"),
    "mounted_none": ("for _, k in ipairs((npc_rolls(a[1], a[2], black, per_gun))) do", "for _, k in ipairs({}) do"),
    "mounted_rank": ("                        by[rank] = 1\n", "                        by.special = 1\n"),
    "mounted_bits": ('    if bit.band(bits, 1) ~= 0 then\n        for k in each_of(s, "scopes") do',
                     '    if true then\n        for k in each_of(s, "scopes") do'),
    "mounted_members": ("            for f, by in pairs(mounted and mounted[s] or {}) do",
                        "            for f, by in pairs(mounted and mounted[e.sec] or {}) do"),
    "blacklist_read": ("        black[x.k] = true\n", "        black[x.k] = nil\n"),
    "on_flag": ("            if ok and on then add(", "            if ok then add("),
    "on_status": ("        if status(sec, m[2]) == 2 then\n            local ok, on",
                  "        if true then\n            local ok, on"),
    "on_combo": ("        add(sec:sub(#parent + 2))\n", ""),
    "on_exist": ("if s and not seen[s] and ini_sys:section_exist(s) then", "if s and not seen[s] then"),
    "on_pcall": ("local ok, on = pcall(function() return obj[m[1]](obj) end)", "local ok, on = true, obj[m[1]](obj)"),
    "upvalue_wrap": ('if type(v) == "function" then held[#held + 1] = v end', "-- not followed"),
    "upvalue_depth": ("for _ = 0, WRAPS do", "for _ = 0, 1 do"),
    "made_model": ("local kit = m and m.entry ~= e and item_of(k)", "local kit = m and item_of(k)"),
    "made_dedupe": ("if key and not seen[key] then", "if key then"),
    "kit_removed": ("local e = not removed[l.k] and ini_sys:section_exist(l.k) and entry_for(l.k)",
                    "local e = ini_sys:section_exist(l.k) and entry_for(l.k)"),
    "kit_eco": ("                if top then", "                if false then"),
    "kit_free": ('add(e, f, v[1] == "true" and (tonumber(v[3]) or 0) or nil, eco)', "add(e, f, tonumber(v[3]) or 0, eco)"),
    "kit_injector": ("for sec, list in pairs(inj and inj.loadout_items or {}) do", "for sec, list in pairs({}) do"),
    "kit_injector_eco": ('if it.economy["st_econ_" .. n] then eco[n] = true end', "eco[n] = true"),
    "kit_injector_faction": ("if not next(it.faction or {}) or it.faction[f] then", "if true then"),
    "kit_inventory": ("add(e, f, (not it.add_to_inventory) and (tonumber(it.points) or 0) or nil, eco)",
                      "add(e, f, tonumber(it.points) or 0, eco)"),
    "kit_group": ('local key = tostring(k.points) .. "|" .. table.concat(ecos, ",")',
                  'local key = table.concat(ecos, ",")'),
    "repair_parent": ('local rt = ini_sys:r_string_ex(ini_sys:r_string_ex(sec, "parent_section") or sec, "repair_type")',
                      'local rt = ini_sys:r_string_ex(sec, "repair_type")'),
    "repair_map": ('local map = script_local(wpo, "get_suitable_kit", "toolkit_map")', "local map = nil"),
    "unlocalized_unread": ("    if v == nil then v = rawget(mod, name) end\n", ""),
    "census_reopened": ("    if census_ini == nil then", "    if true then"),
    "repair_items": ('local ok, list = pcall(GetItemList, "repair")', "local ok, list = false, nil"),
    "repair_once": ("local it = not seen[k] and item_of(k)", "local it = item_of(k)"),
    "camo_carriers": ("if carriers_of[f] and can_drop and weight and can_drop(d, f) then",
                      "if can_drop and weight and can_drop(d, f) then"),
    "camo_sort": ("if w[a] ~= w[b] then return w[a] > w[b] end", "if w[a] ~= w[b] then return w[a] < w[b] end"),
    "camo_once": ("local c = by_name[name]", "local c"),
    "camo_unlock": ("c.locked = c.locked and not unlocked(fd, t)", "c.locked = c.locked"),
    "camo_required": ("c.required = c.required or d.unlock_required == true", "c.required = false"),
    "camo_belongs": ("if d and belongs(fd, s, t) then", "if d then"),
    "camo_guard": ("    if not (e and type(files) == \"table\" and belongs and label_for and unlocked) then return out end\n", ""),
    "risk_upgrades": ("if not g:find(NOT_UPGRADES) then queue[#queue + 1] = g end", "queue[#queue + 1] = g"),
    "risk_zero": ("            if v and v ~= 0 then\n                local x", "            if v then\n                local x"),
    "risk_worst": ("local bad = f.lower_better and math.max or math.min", "local bad = math.min"),
    "risk_damage": ("                elseif f.stat == \"damage\" then\n                    x = v\n", ""),
    "risk_weight": ("x = kg(weight(sec) + (ini_sys:r_float_ex(ps, \"inv_weight\") or 0))", "x = kg(weight(sec))"),
    "risk_sign": ("if x and v > 0 then", "if x then"),
    "kit_sort": ("table.sort(g.factions, function(a, b) return FACTION_AT[a] < FACTION_AT[b] end)", "-- unsorted"),
    "worn_named": ("w = sec:find(\"_verybad$\") ~= nil or mine == theirs or translated(mine) == translated(theirs)",
                   "w = true"),
    "worn_verybad": ("w = sec:find(\"_verybad$\") ~= nil or mine == theirs", "w = mine == theirs"),
    "worn_names": ("if not (worn_round(r) or HIDDEN_ROUNDS[r]) then", "if not HIDDEN_ROUNDS[r] then"),
    "maker_trim": ("if not ini_sys:section_exist(item) and item:find(\"_bad\") then item = item:sub(1, -3) end", ""),
    "maker_guard": ("if ammo_maker and workshop_autoinject then", "if true then"),
    "ap_tip": ("if tip and tip.prop_ap then", "if false then"),
    "kept_grav": ("if s == \"grav\" then return 1 end", ""),
    "kept_list": ("local built_in = (ag.integrated_silencer or {})[base] or", "local built_in ="),
    "kept_status": ("or status(sec, \"silencer_status\") == 1\n", "\n"),
    "kept_parent": ("local base = ini_sys:r_string_ex(sec, \"parent_section\") or sec\n        local built_in",
                    "local base = sec\n        local built_in"),
    "kept_base_speed": ("ini_sys:r_float_ex(base, \"bullet_speed\") or 1,", "p.bullet_speed,"),
    "kept_true": ("if ag and ag.true_falloff and ag.momo_do_falloff then", "if ag and ag.momo_do_falloff then"),
    "kept_gun": ("kept = kept_at(a, 100, sec, p) }", "kept = kept_at(a, 100) }"),
    "effects_zero": ("        if v and v ~= 0 then\n            out[#out + 1] = { id = r[2]",
                     "        if v then\n            out[#out + 1] = { id = r[2]"),
    "effects_named": ("id = not named and \"st_arsenal_round_effect\" or nil", "id = \"st_arsenal_round_effect\""),
    "as_found": ("return worn_round(a) and fresh_round(a) or a", "return a"),
    "effects_stats": ("        effects = effects(sec) }", "        effects = {} }"),
    "icon_table_axis": ("local x1, y1, x2, y2 = utils_xml.get_item_axis(sec, nil, true)",
                        "local x1, y1, x2, y2 = utils_xml.get_item_axis(sec)"),
    "icon_rect_size": ("cw = grid.w or (x2 - x1), ch = grid.h or (y2 - y1) }",
                       "cw = x2 - x1, ch = y2 - y1 }"),
    "burn_always_light": ('    return arg == nil or arg == "Burn" or (hit ~= nil and arg == hit.light_burn)',
                          "    return true"),
    "burn_no_gain": ('    return ini_sys:r_float_ex(ps, "burn_protection") or 0\nend',
                     "    return 0\nend"),
}


def main():
    src = SRC
    mutant = sys.argv[1] if len(sys.argv) > 1 else None
    if mutant:
        old, new = MUTANTS[mutant]
        assert src.count(old) == 1, old
        src = src.replace(old, new)
    lua = L.LuaRuntime(unpack_returned_tuples=True)
    tbl = lambda d: lua.table_from({k: (lua.table_from(v) if isinstance(v, dict) else v) for k, v in d.items()})
    lines = lambda d: lua.table_from({s: lua.table_from([lua.table_from([k, v]) for k, v in ls]) for s, ls in d.items()})
    sections = tbl(SECTIONS)
    lua.execute(STUBS, sections, lua.table_from(TEXT), tbl(RECOIL), tbl(PARTS),
                lua.table_from({name: lines(d) for name, d in FILES.items()}))
    m = lua.eval("function(src) local env = setmetatable({}, {__index = _G}); local f = assert(loadstring(src)); "
                 "setfenv(f, env); f(); return env end")(src)
    lua.globals().arsenal_data = m
    fails = []

    def check(cond, what):
        print(("ok    " if cond else "FAIL  ") + what)
        if not cond:
            fails.append(what)

    same = lua.eval("function(a, b) return rawequal(a, b) end")
    secs = lambda cat: [e.sec for e in m.list(cat).values()]
    names = lambda cat: [e.name for e in m.list(cat).values()]
    vnames = lambda e: [v.name for v in e.variants.values()] if e is not None else None
    # the catalog's groups (its left list): every category in exactly one, in the categories' order
    grouped = [c for gr in m.GROUPS.values() for c in gr.cats.values()]
    cats = list(m.CATEGORIES.values())
    check(grouped == cats, "the groups hold every category once, in their order: %s" % grouped)
    check(m.count() == 60, "thirty-five gun models, seven suits and helmets, eight rounds and ten attachments "
                           "listed: %d" % m.count())
    check(m.get("wpn_ak74_pso") is None and m.entry_for("wpn_ak74_pso") is not None
          and same(m.entry_for("wpn_ak74_pso"), m.get("wpn_ak74")),
          "a scoped combination is not listed, and counts as its gun")
    check(secs("pistols") == ["wpn_fort", "wpn_hidden", "wpn_pm", "wpn_pm_never_kit", "wpn_pm_pm_kit", "wpn_aps",
                              "wpn_usp_45", "wpn_usp_nimble", "wpn_unused", "wpn_zero"]
          and names("pistols") == ["Fort-17", "Hidden Pistol", "PM", "PM Never", "PM Tactical", "Stechkin APS", "USP",
                                   "USP Nimble", "Unused Pistol", "Zero Pistol"],
          "pistols by name, not by section: %s %s" % (secs("pistols"), names("pistols")))
    check(secs("launchers") == ["wpn_rpg7"], "a grenade is not a launcher: %s" % secs("launchers"))
    check(secs("melee") == ["wpn_knife", "wpn_knife8", "wpn_knife7", "wpn_knife2", "wpn_knife9"],
          "a WP_KNIFE class is melee, a knife's attack animation is no gun: %s" % secs("melee"))
    check(not {"wpn_no_name", "wpn_no_icon", "wpn_untranslated"} & set(secs("smgs")),
          "no name, no icon or an untranslated name: not listed: %s" % secs("smgs"))
    check(m.get("mp_wpn_ak74") is None and m.get("wpn_addon_scope") is None and m.get("animation_hit_wpn_knife") is None,
          "multiplayer, attack animations and leftovers skipped")

    # guns that share a name: one model, and its variants
    fort = m.variant_of("wpn_fort17")
    check(fort is not None and fort.sec == "wpn_fort" and fort.name == "Fort-17"
          and list(fort.members.values()) == ["wpn_fort", "wpn_fort17", "wpn_fort_kit2"]
          and same(m.variant_for("wpn_fort17"), fort)
          and vnames(m.get("wpn_fort")) == ["Fort-17"],
          "guns of one name that play the same are one variant, named by the shortest section: %r"
          % ([fort.sec, fort.name, list(fort.members.values())] if fort is not None else None,))
    mp5 = m.get("wpn_mp5")
    check(names("smgs") == ["MP5", "MP5 Frasier", "Upgr"] and vnames(mp5) == ["MP5 (20 rds)", "MP5 (30 rds)"] and same(m.get("wpn_mp5_kurtz"), mp5),
          "a magazine pair: one model, its variants by name: %s %s" % (names("smgs"), vnames(mp5)))
    check(vnames(m.get("wpn_usp")) == ["USP (.45)", "USP (9x19)"],
          "a caliber pair, the caliber the word with a digit: %s" % vnames(m.get("wpn_usp")))
    twin_a, twin_b = m.variant_of("wpn_twin_a"), m.variant_of("wpn_twin_b")
    check(twin_a is not None and twin_b is not None and twin_a.name == "Twin [1]" and twin_b.name == "Twin [2]",
          "what no tag tells apart is numbered: %s" % [twin_a and twin_a.name, twin_b and twin_b.name])
    mount_a, mount_b = m.variant_of("wpn_mount_a"), m.variant_of("wpn_mount_b")
    check(mount_a is not None and mount_b is not None and mount_a.name == "Mount (suppressor mount)" and mount_b.name == "Mount",
          "a value one gun lacks is no difference: %s" % [mount_a and mount_a.name, mount_b and mount_b.name])
    check(m.get("wpn_pm").name == "PM" and vnames(m.get("wpn_pm")) == ["PM"], "a model of one variant has the plain name")
    check(m.entry_for("ammo_545").cat == "ammo", "ammo is listed as ammo")

    # the values the card reads include the upgrades a gun ships with, and so do the tags
    check(m.params("wpn_ak74").rpm == 700, "a gun's values include the upgrades it ships with: rpm %s"
          % m.params("wpn_ak74").rpm)
    check(vnames(m.get("wpn_upg_a")) == ["Upgr (600 RPM)", "Upgr (700 RPM)"],
          "tags read the card's values, shipped upgrades in: %s" % vnames(m.get("wpn_upg_a")))

    # fully upgraded: per group the best upgrade or none; groups opened by an upgrade count, a
    # caliber conversion and a group the gun ships an upgrade in do not
    acc, rof = m.max_stat("wpn_ak74", "accuracy"), m.max_stat("wpn_ak74", "fire_rate")
    check(tuple(acc) == (acc32(0.6, [-0.15]), acc32(0.6, [])) == (69, 59),
          "accuracy fully upgraded, from as it ships, in the engine's float32: %s" % (tuple(acc),))
    check(tuple(rof) == (780, 700), "fire rate fully upgraded, through a group an upgrade opens: %s" % (tuple(rof),))
    check(m.max_stat("wpn_ak74", "damage") is None and m.max_stat("wpn_ak74", "max_range") is None,
          "no maximum for a stat the formulas here do not cover")
    # a gun's maximum kept: asked again (every model page asks for every card row), the same
    # answer and nothing left for the collector (the collector stopped, the JIT off)
    again = lua.eval("""function(m, n)
        if jit then jit.off() end
        collectgarbage("collect"); collectgarbage("stop")
        local before = collectgarbage("count")
        local a, b
        for _ = 1, n do a, b = m.max_stat("wpn_ak74", "accuracy") end
        local kb = collectgarbage("count") - before
        collectgarbage("restart")
        if jit then jit.on() end
        return kb * 1024 / n, a, b
    end""")(m, 500)
    check(again[0] < 1 and (again[1], again[2]) == tuple(acc),
          "a gun's maximum asked again: the same, %.1f bytes a time" % again[0])
    # Full Upgrades: an upgrade reached both as a group of its own and through another's effects
    # counts once: 600 + 50 + 80, not 810 with c2 twice
    fu = tuple(m.max_stat("probe_fu_gun", "fire_rate") or ())
    check(fu == (730, 600), "Full Upgrades' rewrite of a gun: each upgrade once, fully upgraded: %s" % (fu,))

    # armor: by GAMMA's armor class (its repair type; a helmet is a helmet), else by kind;
    # templates, multiplayer suits and an item without an icon are not listed
    check(secs("light") == ["novice_outfit"] and secs("helmets") == ["helm_crafted", "helm_x", "helm_never"]
          and secs("exo") == ["exo_z"]
          and secs("medium") == ["sci_w"] and secs("heavy") == ["heavy_v"],
          "suits by repair type, else kind; helmets: %s" % [secs(c) for c in ("light", "medium", "heavy", "exo", "helmets")])
    check(m.get("outfit_base") is None and m.get("mp_exo_outfit") is None and m.get("tch_helmet") is None,
          "a template without a kind, a multiplayer suit, a helmet template without an icon: not listed")
    jacket = m.get("novice_outfit")
    check(vnames(jacket) == ["Jacket (Shock Res 2%)", "Jacket (Shock Res 3%)"],
          "suits of one name that differ: tagged by the card's values: %s" % vnames(jacket))
    # the card as the inventory shows a live suit: the outfit card's rows, stand-ins in place
    # of functions that need a live suit, their own arguments kept
    def card(sec):
        out = {}
        for r in m.stat_rows(False, sec).values():
            out[r.stat] = lua.globals().card_text(None, sec, r.gr, r.stat)
        return out
    jc = card("novice_outfit")
    want = {"fire_wound_protection": "+4 %", "apres_modifier": "+18 ", "burn_protection": "+41 %",
            "shock_protection": "+2 %", "radiation_protection": "+3 %", "telepatic_protection": None,
            "artefact_count": "1 ", "additional_inventory_weight": "+1.2 kg", "speed_modifier": "111 %"}
    check(jc == want, "a jacket's card: bullets meet its spine armor, values in float32 as the engine keeps "
          "them (burn 0.4 shows 41), BR class 1 - hit fraction rounded up, its speed line: %s" % jc)
    hc = card("helm_x")
    check(hc.get("fire_wound_protection") == "+25 %" and hc.get("burn_protection") == "+2 %"
          and hc.get("radiation_protection") == "+8 %",
          "a helmet: its head armor, the upgrade it ships with in, burn as light burn, which that upgrade "
          "leaves alone: %s" % hc)
    check(m.has_stat_card("novice_outfit") and m.has_stat_card("helm_x") and not m.has_stat_card("wpn_knife"),
          "suits and helmets have a card")
    check(len(m.risk_enhancements("novice_outfit")) == 0, "no R.I.S.K. weapon enhancements for a suit")
    check(card("heavy_v").get("fire_wound_protection") == "+40 %", "a bone a profile does not list takes its default "
          "line: %s" % card("heavy_v").get("fire_wound_protection"))
    # fully upgraded: per group the upgrade whose own change and what it opens add most; an
    # upgrade a group's alternative opens does not count without it; a group the item ships an
    # upgrade in keeps it; burn (light burn), BR class and speed do not move
    mx = {stat: tuple(m.max_stat("novice_outfit", stat) or ()) for stat in
          ("telepatic_protection", "fire_wound_protection", "burn_protection", "artefact_count",
           "additional_inventory_weight", "apres_modifier", "speed_modifier")}
    check(mx == {"telepatic_protection": (19, 0), "fire_wound_protection": (6, 4), "burn_protection": (41, 41),
                 "artefact_count": (2, 1), "additional_inventory_weight": (5.3, 1.2), "apres_modifier": (),
                 "speed_modifier": ()},
          "a jacket fully upgraded: psi through the upgrade that opens another (19, not 16 for the bigger single "
          "one or 24 for both), spine armor added by a profile, burn unmoved, a belt slot, carry weight in float32 to a "
          "tenth (1.1 + 4.2 shows 5.3: 5.4 summed as decimals, 6 as whole kilos): %s" % mx)
    # GAMMA's card since its October 2026 build: the Burn row asks for hit.burn, burn itself,
    # which upgrades raise (b1's 0.2 on the jacket's 0.4), so the max and a plan move with it
    lua.execute('hit = { burn = 1, light_burn = 2 }\n'
                'ADB_BURN = utils_ui.stats_table.outfit.burn_protection.value_functor\n'
                'ADB_BURN[3] = hit.burn\n'
                'grok_actor_damage_balancer.get_adb_constants = (function(get) return function(name)\n'
                '    if name == hit.burn then name = "Burn" end\n'
                '    return get(name) end end)(grok_actor_damage_balancer.get_adb_constants)')
    burn_max = tuple(m.max_stat("novice_outfit", "burn_protection") or ())
    lua.execute('ADB_BURN[3] = hit.light_burn')
    light_max = tuple(m.max_stat("novice_outfit", "burn_protection") or ())
    lua.execute('ADB_BURN[3] = "Burn"')
    check(burn_max == (61, 41) and light_max == (41, 41),
          "the Burn row asking for hit.burn: upgrades in (0.4 + 0.2 shows 61); for hit.light_burn, unmoved: %s %s"
          % (burn_max, light_max))
    # who wears them: a faction's characters of a rank, all its spawn sections together, and those
    # in each model (every visual that drops it, a visual that drops both variants once); a
    # story character as special; a monster's section is no faction
    def worn(sec):
        try:
            return [(r.faction, list(r.ranks.values()), r.special, round(r.best, 3)) for r in m.worn_by(sec).values()]
        except Exception as err:  # a faction without a place in the order
            return "error: %s" % str(err)[:60]
    check(worn("novice_outfit") == [("stalker", ["novice", "trainee"], None, 1.0)]
          and worn("novice_outfit_b") == worn("novice_outfit"),
          "worn by: shares pooled over a faction's sections, each model once per visual: %s" % worn("novice_outfit"))
    check(worn("helm_x") == [("dolg", [], True, 1.0), ("stalker", ["novice", "trainee"], None, 0.667)],
          "a helmet: by rank, and a story character's as special: %s" % worn("helm_x"))
    check(worn("exo_z") == [("stalker", ["novice"], None, 0.125)] and worn("sci_w") == [],
          "worn by nobody: none: %s %s" % (worn("exo_z"), worn("sci_w")))
    # how it drops: the chance by repair type (a novice suit as light), a rare suit's roll, the
    # rank progressive drops need, none when this economy drops none
    def drop(sec):
        d = m.armor_drop(sec)
        return (d.chance, d.rank, d.off)
    g = lua.globals()
    check(drop("novice_outfit") == (70, None, None) and drop("exo_z") == (1.5, 7552, None)
          and drop("helm_x") == (60, 250, None),
          "drops: chance by type, a rare suit's 15%%, the rank its cost needs: %s %s %s"
          % (drop("novice_outfit"), drop("exo_z"), drop("helm_x")))
    g.OUTFIT_DROPS = 3
    full = drop("exo_z")
    g.OUTFIT_DROPS = 1
    off = drop("exo_z")
    g.OUTFIT_DROPS = None
    check(full == (1.5, None, None) and off == (None, None, True),
          "full drops need no rank; with drops off, none: %s %s" % (full, off))
    # the item's own roll, asked of validate_drop itself: GAMMA's May build keeps a rare suit at a
    # roll of 15 or less, its October 2026 build at 50 or less, a helmet with a roll of its own at
    # 50 in both; outfit_drop_mcm's wrapper (the MCM's chance) is left out by asking its ValidateDrop
    lua.execute('''
        KEPT_RNG, KEPT_ECO = math.random, game_difficulties.get_eco_factor
        function make_validate(cutoff)
            return function(section)
                local mode = game_difficulties.get_eco_factor("outfit_drops") or 2
                if death_manager.rare_armors[section] then
                    if math.random(100) > cutoff then return false end
                end
                if section == "helm_x" then
                    if math.random(100) > 50 then return false end
                end
                if mode == 3 then return true end
                return false
            end
        end
        outfit_drop_mcm.ValidateDrop = make_validate(15)
        death_manager.validate_drop = function(section)
            if math.random(100) <= 10 then return outfit_drop_mcm.ValidateDrop(section) end
            return false
        end''')
    restored = lua.eval("function() return rawequal(math.random, KEPT_RNG) and rawequal(game_difficulties.get_eco_factor, KEPT_ECO) end")
    may = (drop("exo_z"), drop("helm_x"), drop("novice_outfit"))
    lua.execute("outfit_drop_mcm.ValidateDrop = make_validate(50)")
    october = (drop("exo_z"), drop("helm_x"), drop("novice_outfit"))
    check(may == ((1.5, 7552, None), (30, 250, None), (70, None, None))
          and october == ((5, 7552, None), (30, 250, None), (70, None, None)) and restored(),
          "an item's own roll, read from validate_drop: a rare suit's 15%% (May build) or 50%% (October), a helmet's "
          "50%%, none for the rest; the RNG and the economy put back: %s %s" % (may, october))
    lua.execute("outfit_drop_mcm.ValidateDrop = nil; death_manager.validate_drop = make_validate(50)")
    plain = drop("exo_z")
    lua.execute("death_manager.validate_drop = function() error('boom') end")
    broken = (drop("exo_z"), drop("helm_x"))
    check(plain == (5, 7552, None) and broken == ((1.5, 7552, None), (60, 250, None)) and restored(),
          "without the wrapper, death_manager's own; one that errors leaves the known rare roll: %s %s" % (plain, broken))
    lua.execute("death_manager.validate_drop, KEPT_RNG, KEPT_ECO, make_validate = nil, nil, nil, nil")
    ranks = [m.rank_at(v) for v in (0, 3998, 3999, 7552, 49999, 90000)]
    check(ranks == ["novice", "novice", "trainee", "experienced", "legend", "legend"],
          "a rating's rank, each up to its bound: %s" % ranks)
    # the Armor Exchange: what a faction's traders take for a suit (how many suits, any one) and
    # what they give for it; a variant counts as its model; a dialog nobody offers is left out
    def ex(sec):
        x = m.exchange(sec)
        return ([(list(g.traders.values()), g.faction, g.cost, g.count) for g in x.gets.values()],
                [(list(t.traders.values()), t.faction, t.cost, t.name) for t in x.takes.values()])
    check(ex("sci_w") == ([(["Petrenko"], "dolg", 10000, 2)], [(["Petrenko"], "dolg", 45000, "Exoskeleton")]),
          "exchange: Duty's trader gives it for one of two suits, and gives a suit for it: %s" % (ex("sci_w"),))
    check(ex("novice_outfit_b") == ([], [(["Petrenko"], "dolg", 10000, "SEVA")]) and ex("heavy_v") == ([], []),
          "a variant of a suit the exchange takes counts; a dialog nobody offers is left out: %s %s"
          % (ex("novice_outfit_b"), ex("heavy_v")))
    opened = g.OPENED[r"plugins\arsenal_census.ltx"]
    check(opened == 1, "the census is opened once, however often it is asked: %s times" % opened)
    # whether a model turns up: what the other sources read, traders (the sell filter, a count
    # and a chance, configs some NPC uses), story gear, bodies' lists (what a body may hold),
    # tasks, the pump station, Homestead, gifts, crafting; what comes of what turns up: Nimble
    # for a gun that does, a kit that does on a gun that does, the Armor Exchange; never: what
    # nothing gives
    UP = ["wpn_ak74", "wpn_pm", "wpn_mp5_nimble", "wpn_rpg7", "wpn_knife2", "wpn_story", "wpn_knife7", "wpn_task",
          "wpn_task2", "wpn_spy", "wpn_guard", "wpn_home", "wpn_abakan", "helm_crafted", "wpn_stash_sil", "wpn_pm_pm_kit",
          "wpn_ak74_rk_kit", "sci_w", "exo_z", "novice_outfit"]
    NEVER = ["wpn_hidden", "wpn_zero", "wpn_unused", "wpn_knife8", "wpn_knife9", "wpn_pm_never_kit", "wpn_usp_nimble",
             "wpn_nothing", "helm_never", "heavy_v", "wpn_aps"]
    def verdicts(lst):
        try:
            return [s for s in lst if not m.obtainable(s)], [s for s in lst if m.obtainable(s)]
        except Exception as err:
            return "error: %s" % str(err)[:80], None
    v_up, v_never = verdicts(UP), verdicts(NEVER)
    check(v_up[0] == [] and v_never[1] == [],
          "what turns up and what never does: up but judged never %s; never but judged up %s" % (v_up[0], v_never[1]))
    # crafting as ui_workshop reads craft.ltx: its numbered pages up to the first number missing,
    # every key less its first two characters, a line of 6, 8 or 10 fields; never [item_combination]
    crafted = lambda sec: bool(m.turns_up_as(sec) and m.turns_up_as(sec).craft)
    cr = {sec: crafted(sec) for sec in ("helm_crafted", "ammo_gauss", "craft_short", "craft_page3", "craft_combo")}
    check(cr == {"helm_crafted": True, "ammo_gauss": True, "craft_short": False, "craft_page3": False,
                 "craft_combo": False},
          "crafted: an x_ and an a_ recipe; not a line short of a field, a page after a missing number or "
          "[item_combination]: %s" % cr)
    u = lambda sec: {k: (list(v.values()) if not isinstance(v, bool) else v) for k, v in m.turns_up_model(sec).items()}
    check(u("wpn_story") == {"story": ["st_strelok", "GENERATE_NAME_x"]} and u("wpn_knife2") == {"trader": True}
          and u("wpn_ak74_rk_kit") == {"rolled": ["AK-74"]} and u("wpn_home") == {"homestead": True},
          "how a model turns up: %s %s %s %s" % (u("wpn_story"), u("wpn_knife2"), u("wpn_ak74_rk_kit"), u("wpn_home")))
    addons = {a: m.addon_turns_up(a) for a in ("kobra", "lam", "ak_kit", "rk_kit", "never_kit", "pm_kit", "wpn_sil",
                                                "wpn_gl", "toz_sil", "stash_sil")}
    check(addons == {"kobra": True, "lam": False, "ak_kit": True, "rk_kit": False, "never_kit": False, "pm_kit": True,
                     "wpn_sil": True, "wpn_gl": True, "toz_sil": False, "stash_sil": True},
          "addons: a fighter's scope roll (not a blacklisted scope; a kit stays on the gun it makes), mounts a "
          "loadout asks for, a stash gun's mount, what traders sell: %s" % addons)
    g = lua.globals()
    g.OUTFIT_DROPS = 1
    m.reset()
    off = m.obtainable("exo_z")
    g.OUTFIT_DROPS = None
    m.reset()
    check(off is False and m.obtainable("exo_z"), "a suit only fighters wear never turns up when bodies drop none")
    # a faction's gear, what turns up only, the likeliest first; special models (what turns up but
    # no ordinary fighter carries and no stash holds); a faction's new-game kit
    def gear(f):
        try:
            return [(x.e.sec, sorted(x.ranks.keys()), x.armor) for x in m.faction_gear(f).values()]
        except Exception as err:
            return "error: %s" % str(err)[:60]
    check(gear("stalker")[:6] == [("novice_outfit", ["novice", "trainee"], True), ("wpn_pm", ["novice"], None),
                                  ("wpn_saiga", ["experienced", "expert", "master", "professional", "veteran"], None),
                                  ("wpn_toz34", ["experienced", "expert", "master", "professional", "veteran"], None),
                                  ("helm_x", ["novice", "trainee"], True), ("wpn_ak74", ["legend", "novice", "trainee"], None)]
          and "wpn_aps" not in [x[0] for x in gear("stalker")],
          "a faction's gear, carried and worn, the likeliest first, what never turns up left out: %s" % (gear("stalker"),))
    spec = {x: m.special(x) for x in ("wpn_story", "wpn_knife2", "wpn_ak74_rk_kit", "wpn_ak74", "wpn_pm", "wpn_rpg7",
                                      "wpn_nothing", "sci_w", "novice_outfit")}
    check(spec == {"wpn_story": True, "wpn_knife2": True, "wpn_ak74_rk_kit": True, "wpn_ak74": False, "wpn_pm": False,
                   "wpn_rpg7": False, "wpn_nothing": False, "sci_w": True, "novice_outfit": False},
          "special: turns up, but no ordinary fighter carries or wears it and no stash holds it: %s" % spec)
    kit = sorted(x.sec for x in m.kit_models("bandit").values())
    check(kit == ["wpn_ak74", "wpn_knife", "wpn_mp5_kurtz", "wpn_pm", "wpn_toz34"],
          "a faction's new-game kit, the injector's too: %s" % kit)
    hm = tuple(m.max_stat("helm_x", "radiation_protection") or ())
    check(hm == (8, 8), "a helmet's group with its shipped upgrade takes no other: %s" % (hm,))

    # what fits, and what a gun is made of
    att = m.attachments("wpn_ak74")
    fits = ([x.name for x in att.scopes.values()], [x.name for x in att.lasers.values()],
            [(x.name, x.makes) for x in att.kits.values()], [x.name for x in att.suppressors.values()],
            [(x.name, list(x.ammo.values())) for x in att.launchers.values()])
    check(fits == (["Kobra"], ["LAM"], [("Tactical Kit", "AK-74 Tactical"), ("RK kit", "AK-74 RK")], ["PBS-1"],
                   [("GP-25", ["VOG-25"])]),
          "scopes, laser modules, kits (named for the gun they make), suppressor, launcher with its grenades: %s"
          % (fits,))
    isg = m.attachments("wpn_isg")
    isg_fit = ([x.name for x in isg.scopes.values()], len(isg.lasers), isg.builtin.laser, att.builtin.laser)
    check(isg_fit == (["Kobra", "LAM"], 0, True, False),
          "a gun with its own laser: its combinations carry the laser, so a scope stays a scope, and the "
          "laser is built in: %s" % (isg_fit,))
    kurtz = [(x.name, x.makes) for x in m.attachments("wpn_mp5").kits.values()]
    check(kurtz == [("MP5K kit", "MP5 (20 rds)")], "a kit that makes a variant in the catalog names it: %s" % kurtz)
    pm_sil = [(x.name, x.upgrade) for x in m.attachments("wpn_pm").suppressors.values()]
    mp5_gl = [(x.name, x.upgrade, list(x.ammo.values())) for x in m.attachments("wpn_mp5").launchers.values()]
    check(pm_sil == [("PBS-1", True)] and mp5_gl == [("GP-25", True, ["VOG-25"])],
          "a suppressor or launcher an upgrade mounts, marked so: %s %s" % (pm_sil, mp5_gl))
    check([x.upgrade for x in att.suppressors.values()] == [None],
          "the gun's own suppressor is not marked: %s" % [x.upgrade for x in att.suppressors.values()])

    # what goes on the guns, listed in its own right: known by the guns that take it, under
    # scopes, suppressors or accessories as a gun's page sorts it; one without an icon left out
    check(secs("scopes") == ["kobra", "pu_scope"] and names("scopes") == ["Kobra", "PU"],
          "scopes: a gun's scope wherever its list names it, the TOZ's through scopes_sect: %s %s"
          % (secs("scopes"), names("scopes")))
    check(secs("accessories") == ["kit2", "wpn_gl", "lam", "never_kit", "pm_kit", "rk_kit", "ak_kit"],
          "accessories: launchers, kits, and a laser module even where a gun with its own laser takes it as a "
          "scope: %s" % secs("accessories"))
    sil = m.get("wpn_sil_light")
    check(secs("suppressors") == ["wpn_sil_light"] and vnames(sil) == ["PBS-1 (0.1 kg)", "PBS-1 (0.2 kg)"],
          "suppressors of one name: one model, its variants by weight: %s %s" % (secs("suppressors"), vnames(sil)))
    check(m.get("kurtz") is None and m.entry_for("kurtz") is None,
          "an attachment without an icon is not listed")
    rpg = m.get("wpn_rpg7")
    check(rpg is not None and rpg.cat == "launchers" and "wpn_rpg7" not in secs("accessories"),
          "a gun a launcher mount names stays a gun: %s" % (rpg and rpg.cat))

    def fits(sec):
        try:
            return [(f.e.name, f.how, f.makes, f.upgrade, list(f.ammo.values()) if f.ammo else None)
                    for f in m.fits(sec).values()]
        except Exception as err:
            return "error: %s" % str(err)[:80]
    check(fits("kobra") == [("MP5", "scopes", None, None, None), ("Saiga-12", "kits", "Saiga Kobra", None, None),
                            ("AK-74", "scopes", None, None, None), ("ISG Rifle", "scopes", None, None, None)],
          "what an attachment fits: the guns that take it, by category, then name; a scope that is a kit on one "
          "gun stays a scope: %s" % (fits("kobra"),))
    check(fits("lam") == [("AK-74", "lasers", None, None, None), ("ISG Rifle", "scopes", None, None, None)],
          "how it goes on each gun: a laser module on one, a scope on a gun with its own laser: %s" % (fits("lam"),))
    check(fits("wpn_sil") == [("PM", "suppressors", None, True, None), ("USP", "suppressors", None, None, None),
                              ("AK-74", "suppressors", None, None, None)],
          "a suppressor's guns, every section of its model's, one an upgrade mounts marked so: %s" % (fits("wpn_sil"),))
    check(fits("wpn_gl") == [("MP5", "launchers", None, True, ["VOG-25"]),
                             ("AK-74", "launchers", None, None, ["VOG-25"])],
          "a launcher's guns, with the grenades it fires from each: %s" % (fits("wpn_gl"),))
    check(fits("pm_kit") == [("PM", "kits", "PM Tactical", None, None)]
          and fits("kit2") == [("Fort-17", "kits", None, None, None)],
          "a kit names the gun it makes, one for looks none; a model of two sections that take it is named "
          "once: %s %s" % (fits("pm_kit"), fits("kit2")))
    check(fits("wpn_ak74") == [] and fits("ammo_545") == [] and fits("nothing_here") == [] and fits("wpn_rpg7") == [],
          "a gun (one a launcher mount names too), a round or what is not listed fits nothing")

    def rows(sec, fn):
        try:
            return [(c.faction, list(c.ranks.values()), c.special) for c in fn(sec).values()]
        except Exception as err:
            return "error: %s" % str(err)[:80]
    mk = rows("kobra", m.mounted_on)
    check(mk == [("stalker", ["novice", "trainee", "legend"], None), ("army", ["veteran"], None), ("isg", [], True)]
          and rows("ak_kit", m.mounted_on) == mk[:2],
          "the fighters whose guns may come with it: a loadout line that asks for a scope on a gun that takes it, "
          "not one that asks for a suppressor only: %s" % (mk,))
    ms = rows("wpn_sil", m.mounted_on)
    check(ms == [("stalker", ["novice", "trainee", "legend"], None)] and rows("lam", m.mounted_on) == []
          and rows("rk_kit", m.mounted_on) == [] and rows("wpn_ak74", m.mounted_on) == [],
          "a suppressor the line asks for on a gun that takes one; never a blacklisted scope, nor a kit that "
          "makes a gun of its own: %s" % (ms,))
    mt = rows("toz_sil", m.mounted_on)
    check(mt == [] and not m.addon_turns_up("toz_sil"),
          "a suppressor whose chance is 0, the line's own or the economy's default, never comes: %s" % (mt,))
    ck = rows("kobra", m.carriers)
    stalker_gear = [x[0] for x in gear("stalker")]
    check(ck == [("stalker", ["experienced", "professional", "veteran", "expert", "master"], None)]
          and "kobra" not in stalker_gear,
          "an attachment carried loose is carried, but never a faction's gear to hear of: %s %s" % (ck, stalker_gear))
    up = {s: m.obtainable(s) for s in ("kobra", "pu_scope", "lam", "ak_kit", "rk_kit", "never_kit", "pm_kit",
                                        "kit2", "wpn_sil", "wpn_sil_light", "wpn_gl")}
    check(up == {"kobra": True, "pu_scope": False, "lam": False, "ak_kit": True, "rk_kit": False,
                 "never_kit": False, "pm_kit": True, "kit2": False, "wpn_sil": True, "wpn_sil_light": True,
                 "wpn_gl": True},
          "an attachment turns up on a fighter's gun or a stash's, or as anything else does: %s" % up)
    check(m.special("pm_kit") is False and m.special("wpn_gl") is False,
          "an attachment is never a gunsmith's word of mouth")
    check(not m.has_stat_card("kobra") and not m.has_stat_card("wpn_sil") and m.has_stat_card("wpn_ak74"),
          "an attachment has no stat card, so nothing to compare")
    # a weapon stand-in that counts how often its flags are asked
    wobj = lua.eval("function(sec, sil, gl, sc) local o = { n = 0 } "
                    "o.section = function() return sec end "
                    "o.weapon_is_silencer = function() o.n = o.n + 1 if sil == 'err' then error('no') end return sil end "
                    "o.weapon_is_grenadelauncher = function() o.n = o.n + 1 return gl end "
                    "o.weapon_is_scope = function() o.n = o.n + 1 return sc end return o end")

    def on(*a):
        o = wobj(*a)
        try:
            return list(m.mounted_addons(o).values()), o.n
        except Exception as err:
            return "error: %s" % str(err)[:80], o.n
    ons = [on("wpn_ak74_kobra", False, False, False), on("wpn_ak74", True, True, False),
           on("wpn_ak74", False, False, False), on("wpn_ak74_rk_kit", False, False, False),
           on("wpn_builtin_sil", True, False, False), on("wpn_ak74", "err", True, False),
           on("wpn_ak74_pso", False, False, False), on("ammo_545", True, True, True)]
    check(ons == [(["kobra"], 0), (["wpn_sil", "wpn_gl"], 2), ([], 2), ([], 0), ([], 0), (["wpn_gl"], 2), ([], 0),
                  ([], 0)],
          "a weapon's attachments: the scope its section combines with, the mounts its flags say are on, a flag "
          "asked only where the section takes the mount; not a built-in suppressor, a kit's own gun, a flag that "
          "fails, nor a combination's name that is no item: %s" % ons)
    opts = m.upgrade_options("wpn_ak74")
    cal = [list(c.values()) for c in opts.calibres.values()]
    check(cal == [["9x19 FMJ"]] and list(opts.fire_modes.values()) == ["1 / 3 / A"],
          "an upgrade's other caliber (its ammo) and fire modes: %s %s" % (cal, list(opts.fire_modes.values())))
    mags = [(x.name, x.rounds) for x in m.mags("wpn_ak74").values()]
    check(mags == [("AK-74 Magazine", 30), ("AK-74 Drum", 60)] and len(m.mags("wpn_pm")) == 0,
          "the magazines of a gun's group, fewest rounds first, unknown ones left out; none for a gun without: %s"
          % mags)
    binder, lua.globals().magazine_binder = lua.globals().magazine_binder, None
    try:
        none = len(m.mags("wpn_ak74"))
    except Exception as err:  # the guard is gone
        none = "error: %s" % str(err)[:60]
    lua.globals().magazine_binder = binder
    check(none == 0, "no magazines while Mags Redux does not run: %s" % none)
    gets = [(x.name, x.cost) for x in m.nimble("wpn_mp5").gets.values()]
    frm = [(list(x.names.values()), x.cost) for x in m.nimble("wpn_mp5_nimble")["from"].values()]
    check(gets == [("MP5 Frasier", 65000)] and len(m.nimble("wpn_mp5_kurtz").gets) == 0,
          "what Nimble gives for a gun, not for another variant of its name: %s" % gets)
    check(frm == [(["MP5 (30 rds)"], 65000)], "what Nimble takes for his gun, guns not in the list left out: %s" % frm)
    nimble, lua.globals().NimbleTrade = lua.globals().NimbleTrade, None
    try:
        none = len(m.nimble("wpn_mp5").gets)
    except Exception as err:  # the guard is gone
        none = "error: %s" % str(err)[:60]
    lua.globals().NimbleTrade = nimble
    check(none == 0, "nothing from Nimble without his script: %s" % none)

    # where a gun turns up: the fighters that carry it, the likeliest first, ranks lowest first
    def carriers(sec):
        return [(c.faction, list(c.ranks.values()), c.special, round(c.best, 3)) for c in m.carriers(sec).values()]
    ak = carriers("wpn_ak74")
    check(ak == [("stalker", ["novice", "trainee", "legend"], None, 0.6), ("army", ["veteran"], None, 0.25)],
          "fighters that carry a gun: its share of a slot's weight (a missing gun left out), the ranks with their "
          "own loadout; a sniper's loadout under his faction and rank: %s" % ak)
    mp5c = carriers("wpn_mp5_kurtz")
    check(mp5c == [("isg", [], True, 1.0), ("stalker", ["novice", "trainee", "legend"], None, 0.4)],
          "a model's variants count together (a line without a weight weighs 10); a squad without a rank is "
          "special; the likeliest first: %s" % mp5c)
    toz = carriers("wpn_toz34")
    check(toz == [("stalker", ["experienced", "professional", "veteran", "expert", "master"], None, 1.0),
                  ("army", ["veteran"], None, 0.75)],
          "ranks without a loadout of their own take the faction's: %s" % toz)
    pm = carriers("wpn_pm")
    check(len(pm) == 13 and pm[0] == ("stalker", ["novice"], None, 1.0)
          and all(c[1] == list(m.RANKS.values()) for c in pm[1:]) and [c[0] for c in pm] == FACTIONS,
          "a faction without loadouts takes the default; ties in faction order: %s" % pm[:3])
    check(carriers("wpn_aps") == [], "a gun weighted 0 is carried by nobody: %s" % carriers("wpn_aps"))

    # stashes: a model's odds of being in one stash, by level (golden values from the stash
    # script's rules, worked out apart from arsenal_data: scratchpad stash_golden.py)
    def odds(sec):
        o = m.stash_odds(sec)
        return None if o is None else [(r.lvl, r.common, r.rare) for r in o.values()]

    def near(got, want):
        return got is not None and len(got) == len(want) and all(
            g[0] == w[0] and abs(g[1] - w[1]) < 1e-9 and abs(g[2] - w[2]) < 1e-9 for g, w in zip(got, want))

    AK = [("l10_radar", 0.919968775539, 0.985295984571), ("l08_yantar", 0.886046180658, 0.972329854898),
          ("l03_agroprom", 0.804411684155, 0.931823649029)]
    check(near(odds("wpn_ak74_pso"), AK),
          "a model's odds in one stash (its scoped copy's tier too, rounded up; a multi-use item with a use gone "
          "in its pool), the likeliest common first, three at most, a level marked stashes skip left out: %s"
          % odds("wpn_ak74_pso"))
    RPG = [("l01_escape", 0.0, 0.712013464974), ("l02_garbage", 0.0, 0.522113752215)]
    check(near(odds("wpn_rpg7"), RPG), "a kind only rare stashes hold: %s" % odds("wpn_rpg7"))
    lv = lambda sec: (None if m.stashes(sec) is None else list(m.stashes(sec).values()))
    check(lv("wpn_ak74_pso") == ["l10_radar", "l08_yantar", "l03_agroprom"], "stashes: the levels of the odds, "
          "in order: %s" % lv("wpn_ak74_pso"))
    never = [odds(s) for s in ("wpn_toz34", "wpn_mp5", "wpn_aps", "wpn_knife")]
    check(never == [None] * 4, "never: a tier no roll beats, a kind in no table, a gun too cheap, a gun not in "
          "the list: %s" % never)
    check(m.stashable("wpn_ak74") and not m.stashable("wpn_toz34"), "stashable: whether stashes ever hold it")
    check(odds("wpn_pm") is None, "not at an economy that bars it: %s" % odds("wpn_pm"))
    g = lua.globals()
    g.ECO = 1
    check(near(odds("wpn_pm"), [("l01_escape", 0.791067449258, 0.0)]), "at another economy it is: %s"
          % odds("wpn_pm"))
    g.ECO = 2
    g.RAG = True
    RAG = [("l10_radar", 0.942848532059, 0.989508663285), ("l08_yantar", 0.914697962655, 0.979233067489),
           ("l03_agroprom", 0.842654149325, 0.945004842164)]
    check(near(odds("wpn_ak74_pso"), RAG), "Rag and Bone: 200 more to fill: %s" % odds("wpn_ak74_pso"))
    g.RAG = False
    check(near(odds("wpn_ak74_pso"), AK), "and back without it: %s" % odds("wpn_ak74_pso"))
    tm = g.treasure_manager
    keep = tm.set_random_stash
    wrap = lua.eval("function(f) return function(...) return f(...) end end")
    tm.set_random_stash = wrap(wrap(keep))
    check(near(odds("wpn_ak74_pso"), AK), "the level lists behind mods' wrappers of the stash function: %s"
          % odds("wpn_ak74_pso"))
    tm.set_random_stash = lua.eval("function() return nil end")
    check(odds("wpn_ak74") == [] and lv("wpn_ak74") == [], "in stashes, no levels named, when the level lists "
          "cannot be read: %s" % odds("wpn_ak74"))
    tm.set_random_stash = keep
    g.treasure_manager = None
    m.reset()
    try:
        none = odds("wpn_ak74")
    except Exception as err:  # the guard is gone
        none = "error: %s" % str(err)[:60]
    g.treasure_manager = tm
    m.reset()
    check(none is None, "nothing from stashes without the stash script: %s" % none)

    # rounds: listed when a weapon fires them (a launcher's grenades with the launcher), not a
    # worn copy, a knife's stand-in ammo or a cartridge no gun fires; a worn round found counts
    # as the fresh one. Golden values: scratchpad rounds_golden.py, from the game's formulas.
    # A _bad round named apart from its fresh round (ArtiGrok's anomalous rounds) is a round.
    secs = lambda c: [e.sec for e in m.list(c).values()]
    check(secs("ammo") == ["ammo_12x70_buck", "ammo_12x76_dart", "ammo_545_ap", "ammo_545", "ammo_545_ap_bad",
                           "ammo_9x18", "ammo_9x19", "ammo_vog"], "rounds listed, by name: %s" % secs("ammo"))
    unlisted = [s for s in ("ammo_545_bad", "ammo_545_verybad", "ammo_vog_bad", "ammo_knife", "ammo_unfired",
                            "ammo_12x70_buck_self", "ammo_battery") if m.get(s) is not None]
    check(unlisted == [], "not a worn round, a knife's ammo, a cartridge no gun fires, a round the inventory hides, a "
          "device's: %s" % unlisted)
    check(list(m.ammo_names("wpn_saiga").values()) == ["12x70 Buckshot", "12x76 Dart"], "names: not the hidden round: %s"
          % list(m.ammo_names("wpn_saiga").values()))
    worn = [m.entry_for(s) and m.entry_for(s).sec
            for s in ("ammo_545_bad", "ammo_545_verybad", "ammo_vog_bad", "ammo_545_ap_bad", "wpn_ak74_bad")]
    check(worn == ["ammo_545", "ammo_545", "ammo_vog", "ammo_545_ap_bad", None],
          "a worn round counts as the fresh one, a _verybad one under a name of its own too (the converter swaps "
          "it); a _bad round named apart is its own; only a round: %s" % worn)
    check(vnames(m.get("ammo_545")) == ["5.45x39 FMJ (AP 27)", "5.45x39 FMJ (AP 30)"],
          "rounds of one name told apart by AP: %s" % vnames(m.get("ammo_545")))

    def rounds(sec):
        return [(r.sec, r.name, r.damage, r.ap, r.speed, r.pellets, round(r.kept, 12) if r.kept else None)
                for r in m.gun_rounds(sec).values()]
    want = [("ammo_12x70_buck", "12x70 Buckshot", 16, 3, 399, 9, 0.285714285714),
            ("ammo_12x76_dart", "12x76 Dart", 60, 42, 350, None, 0.6)]
    check(rounds("wpn_saiga") == want, "a gun's rounds: damage (hit power x k_hit / 1.5), AP, the card's speed with "
          "each, pellets, damage left at 100 m: %s" % rounds("wpn_saiga"))
    check([r[0:3] for r in rounds("wpn_ak74")] == [("ammo_545", "5.45 FMJ", 38), ("ammo_545_alt", "5.45 FMJ", 33),
                                                  ("ammo_545_ap", "5.45x39 AP", 36), ("ammo_545_ap_bad", "5.45 AP+", 26)],
          "a gun's rounds leave the worn ones out, not an anomalous one; 0.5 x 1.14 / 1.5 is 38, as the descriptions "
          "read: %s" % [r[0:3] for r in rounds("wpn_ak74")])
    grav = m.round_stats("ammo_545_ap_bad")
    check(m.ap_of("ammo_545_ap_bad") == 33 and grav.ap == 33 and len(grav.effects) == 0
          and round(m.kept_at("ammo_545_ap_bad", 100), 12) == round(1 / (1 + 0.5 * (0.005 / 1.09)), 12),
          "without ArtiGrok an anomalous round reads as any: AP 32.6 rounded, no effects, GBO's falloff: %s %s %s"
          % (m.ap_of("ammo_545_ap_bad"), len(grav.effects), m.kept_at("ammo_545_ap_bad", 100)))
    rs = m.round_stats("ammo_12x70_buck")
    kept = rs.kept and [round(rs.kept[d], 12) for d in (50, 100, 200)]
    check((rs.damage, rs.ap, rs.pellets, rs.speed, kept) == (0.42, 3, 9, 1.425, [0.444444444444, 0.285714285714,
                                                                                 0.166666666667]),
          "a round's own values: %s" % ((rs.damage, rs.ap, rs.pellets, rs.speed, kept),))
    check(round(m.kept_at("ammo_545_alt", 100), 12) == 0.988235294118 and m.kept_at("ammo_drag", 100) is None,
          "falloff with GBO's 0.05 for a round without air resistance; none where its formula breaks down: %s %s"
          % (m.kept_at("ammo_545_alt", 100), m.kept_at("ammo_drag", 100)))
    gs = m.round_stats("ammo_vog")
    check((gs.damage, gs.ap, gs.speed, gs.kept) == (0.8, 35, None, None), "a grenade's: no speed or falloff: %s"
          % ((gs.damage, gs.ap, gs.speed, gs.kept),))
    fb = lambda sec: [e.sec for e in m.fired_by(sec).values()]
    check(fb("ammo_9x18") == ["wpn_fort", "wpn_pm", "wpn_pm_pm_kit"] and fb("ammo_vog") == ["wpn_ak74"]
          and fb("ammo_545_bad") == ["wpn_ak74"] and fb("ammo_545_ap_bad") == ["wpn_ak74"],
          "fired by: the guns that chamber it, a launcher its grenade (not a gun without one), by category then name: "
          "%s %s %s %s" % (fb("ammo_9x18"), fb("ammo_vog"), fb("ammo_545_bad"), fb("ammo_545_ap_bad")))
    check(m.hit_power("wpn_saiga") == 0.6, "hit power: the first of its four values, which r_float_ex cannot read: %s"
          % m.hit_power("wpn_saiga"))

    # jams: the engine's misfire at the condition GAMMA keeps guns at (none when it is above
    # misfire_start_condition), and Weapon Parts Overhaul's with parts at 60-79%
    def jam(sec):
        try:
            j = m.jam_chance(sec)
        except Exception as err:
            return "error: %s" % str(err)[:60]
        return None if j is None else (round(j.base, 6), j.worn)
    check(jam("wpn_saiga") == (0, 0.017), "jams: none from the engine above its start condition; 1.7%% a shot with "
          "worn parts: %s" % (jam("wpn_saiga"),))
    check(jam("wpn_pm") == (0.003, None), "the engine's misfire at the start condition, no parts: %s" % (jam("wpn_pm"),))
    check(jam("wpn_fort") == (0.011488, None), "below the start condition, toward the end chance: %s" % (jam("wpn_fort"),))
    # a worn gun that also misfires from the engine: either roll jams it, 1 - (1 - base)(1 - worn),
    # as GAMMA's tooltip has worked it out since its October 2026 build (it added them before)
    g = lua.globals()
    parts = g.itms_manager.ini_parts
    g.itms_manager.ini_parts = lua.eval('{ r_string_ex = function(self, s, k) '
                                        'return s == "con_parts_list" and k == "wpn_fort" and "prt_barrel" or nil end }')
    jf = m.jam_chance("wpn_fort")
    g.itms_manager.ini_parts = parts
    jp = m.jam_chance("wpn_pm")
    both = round(jf.both, 9) if jf.both is not None else None
    check((round(jf.base, 6), jf.worn) == (0.011488, 0.014) and both == round(1 - (1 - jf.base) * (1 - jf.worn), 9)
          and both != round(jf.base + jf.worn, 9) and jp.both is None,
          "worn parts and the engine's misfire: either roll, not their sum; none without parts: %s %s"
          % ((jf.base, jf.worn, jf.both), jp.both))
    check(m.special("ammo_545") is False and m.special("ammo_vog") is False, "ammo is never special")
    g = lua.globals()
    g.JAM = 0.5
    check(jam("wpn_saiga") == (0, 0.011), "the MCM's jam chance: %s" % (jam("wpn_saiga"),))
    g.JAM = 0.75
    aj = g.arti_jamming
    g.arti_jamming = None
    check(jam("wpn_saiga") == (0, None), "no parts' jams without WPO: %s" % (jam("wpn_saiga"),))
    g.arti_jamming = aj
    lock = g.grok_gun_condition_fixed
    g.grok_gun_condition_fixed = None
    check(jam("wpn_saiga") is None, "no number without the condition lock: %s" % (jam("wpn_saiga"),))
    g.grok_gun_condition_fixed = lock
    # a built-in suppressor jams the gun as well (arti_jamming's get_silencer_jam_chance): with parts,
    # whatever their wear, math_random(1000) against misfire_start_prob x 330, 1 under 0.002. The
    # Vintorez's 0.006 is 1.98, a thousandth a shot; the MP5SD's 0.0027 is 0.891, never; the VSSK's
    # 0.0009 is 1. A gun without parts never rolls it (the PM's engine misfire stays 0.003)
    saiga, pm = sections["wpn_saiga"], sections["wpn_pm"]
    keep = saiga["misfire_start_prob"]
    saiga["silencer_status"], pm["silencer_status"] = "1", "1"
    sj = {}
    for sp in ("0.006", "0.0027", "0.0009"):
        saiga["misfire_start_prob"] = sp
        j = m.jam_chance("wpn_saiga")
        sj[sp] = (round(j.base, 6), j.worn, round(j.both, 9))
    sj["pm"] = jam("wpn_pm")
    saiga["misfire_start_prob"], saiga["silencer_status"], pm["silencer_status"] = keep, None, None
    check(sj == {"0.006": (0.001, 0.017, round(1 - 0.999 * 0.983, 9)), "0.0027": (0, 0.017, 0.017),
                 "0.0009": (0.001, 0.017, round(1 - 0.999 * 0.983, 9)), "pm": (0.003, None)},
          "a built-in suppressor's jam, in whole thousandths, in base and in both; none without parts: %s" % sj)

    # traders by tier: per row the tier, what unlocks it (any of the entries that stock it), who
    def sold(sec):
        return [(r.tier, sorted((k, v) for k, v in r.need.items()) if r.need else r.need, list(r.traders.values()))
                for r in m.sold_by(sec).values()]
    check(sold("ammo_9x18") == [(1, False, ["Beard", "Owl"]), (2, [("drugkit", True)], ["other traders"])],
          "sold by: a tier everyone gets; a config whose characters have no names: %s" % sold("ammo_9x18"))
    check(sold("ammo_545") == [(2, [("goodwill", 500), ("heavy", True)], ["Beard", "Owl"]), (2, [("kits", 1)], ["mechanics"])],
          "the least goodwill with any faction, or Heavy Pockets; a generic config by its trade, the fewest "
          "toolkits: %s" % sold("ammo_545"))
    check(sold("ammo_545_ap") == [(3, [("goodwill", 1000), ("heavy", True)], ["Beard", "Owl"])],
          "a higher tier: %s" % sold("ammo_545_ap"))
    check(sold("wpn_knife2") == [(1, False, ["Sidorovich", "mechanics"])] and sold("ammo_vog") == [(2, [("story", True)],
                                                                                                ["Sidorovich"])],
          "names, then trades; an info portion is story progress: %s %s" % (sold("wpn_knife2"), sold("ammo_vog")))

    # guns and armor a new mod adds to a trader's stock: sold, unless GAMMA's Weapon Armor Trading
    # Fix keeps every gun, suit and helmet back (its option can be off); knives and ammo stay
    lua.execute('''
        REAL_INI = ini_file
        local MORE = { "wpn_pm", "helm_never", "heavy_v", "wpn_knife" }
        function ini_file(name)
            local o = REAL_INI(name)
            if name ~= "items\\\\trade\\\\trade_a.ltx" then return o end
            local p = setmetatable({}, { __index = o })
            function p:line_count(sec) return o:line_count(sec) + (sec == "supplies_1" and #MORE or 0) end
            function p:r_line_ex(sec, i, a, b)
                local n = o:line_count(sec)
                if i >= n then return true, MORE[i - n + 1], "1, 1" end
                return o:r_line_ex(sec, i, a, b)
            end
            return p
        end''')

    def stocked(setup):
        lua.execute(setup)
        m.reset()
        return [s for s in ("wpn_pm", "helm_never", "heavy_v", "wpn_knife", "wpn_knife2", "ammo_vog")
                if m.turns_up_as(s) and m.turns_up_as(s).trader]
    without = stocked("zzz_cxv_wpn_armor_selling = nil")
    kept = stocked("zzz_cxv_wpn_armor_selling = { vendor_checking = true }")
    option_off = stocked("zzz_cxv_wpn_armor_selling = { vendor_checking = false }")
    lua.execute("ini_file, zzz_cxv_wpn_armor_selling = REAL_INI, nil")
    m.reset()
    check(without == option_off == ["wpn_pm", "helm_never", "heavy_v", "wpn_knife", "wpn_knife2", "ammo_vog"],
          "guns and armor in a trader's stock: sold without the trading fix, or with its option off: %s %s"
          % (without, option_off))
    check(kept == ["wpn_knife", "wpn_knife2", "ammo_vog"], "with it, knives and ammo only: %s" % kept)

    # bodies' rounds: for the guns fighters carry, by item_count
    body = {s: bool(m.turns_up_as(s) and m.turns_up_as(s).corpse) for s in ("ammo_545", "ammo_545_ap", "ammo_12x76_dart",
                                                               "ammo_12x76_zhekan", "ammo_12x70_buck", "ammo_vog",
                                                               "ammo_9x19", "ammo_9x18", "ammo_unfired", "ammo_loose_vog")}
    check(body == {"ammo_545": True, "ammo_545_ap": False, "ammo_12x76_dart": True, "ammo_12x76_zhekan": True,
                   "ammo_12x70_buck": False, "ammo_vog": True, "ammo_9x19": True, "ammo_9x18": False,
                   "ammo_unfired": False, "ammo_loose_vog": False},
          "bodies' rounds: a carried gun's with an item_count (the FMJ through its worn copy), a dart's slug, a "
          "launcher's grenade without one, not a round in a community's list: %s" % body)
    # since GAMMA 0.9.5.1 bodies roll a launcher's grenade by faction, whatever gun they held
    ROLLED = ("ammo_vog", "ammo_vog-25", "ammo_m209", "ammo_og")
    for s in ROLLED[1:]:
        sections[s] = tbl({s: dict(kind="w_ammo", grenade_ammo="true")})[s]

    def rolled(setup):
        lua.execute(setup)
        m.reset()
        return [s for s in ROLLED if m.turns_up_as(s) and m.turns_up_as(s).corpse]
    own = rolled('''
        local gl_comm_ammo_table = { bandit = "ammo_og", stalker = "ammo_gone" }
        function death_manager.try_spawn_grenades(npc) return gl_comm_ammo_table end''')
    mix = rolled('''
        local gl_comm_ammo_table = { zombied = "mix" }
        function death_manager.try_spawn_grenades(npc) return gl_comm_ammo_table end''')
    hidden = rolled("function death_manager.try_spawn_grenades(npc) end")
    before = rolled("death_manager.try_spawn_grenades = nil")
    for s in ROLLED[1:]:
        sections[s] = None
    m.reset()
    check(own == ["ammo_og"], "0.9.5.1's bodies: the grenades their factions use, not their guns': %s" % own)
    check(mix == ["ammo_vog-25", "ammo_m209"] and hidden == mix,
          "a mixed faction's: either kind; both when the table can't be read: %s %s" % (mix, hidden))
    check(before == ["ammo_vog"], "older GAMMA: the carried guns' grenades: %s" % before)

    # bullets against armor: class and protection as the damage balancer rounds them, what gets
    # through stopped and pierced, the strongest round stopped and the weakest that pierces
    def pen(sec):
        p = m.penetration(sec)
        return (p["class"], p.protection, round(p.stopped, 9), round(p.pierced, 9),
                p.holds and (p.holds.sec, p.holds.ap), p.fails and (p.fails.sec, p.fails.ap), p.stops, p.of)
    check(pen("novice_outfit") == (0.18, 0.04, 0.576, 0.96, ("ammo_9x18", 14), ("ammo_9x19", 25), 1, 5),
          "a jacket: class 0.18 (1 - 0.83 rounded up), protection 0.04, stops 9x18 only: %s" % (pen("novice_outfit"),))
    check(pen("helm_x") == (0.31, 0.25, 0.45, 0.75, ("ammo_545", 27), ("ammo_12x76_dart", 42), 3, 5),
          "a helmet: its head armor: %s" % (pen("helm_x"),))
    check(pen("heavy_v") == (0.25, 0.4, 0.36, 0.6, ("ammo_9x19", 25), ("ammo_545", 27), 2, 5),
          "a tie stops a round: %s" % (pen("heavy_v"),))
    g.LIMIT = 0.3
    check(pen("heavy_v")[1:4] == (0.3, 0.42, 0.7), "protection at most the limit: %s" % (pen("heavy_v"),))
    g.LIMIT = 0.65

    # a gun a kit makes of another model, and new-game kits
    made = [(x["from"], x.kit) for x in m.made_from("wpn_pm_copy_pm_kit").values()]
    check(made == [("PM", "PM kit")], "a gun a kit makes of another model, once: %s" % made)
    check(len(m.made_from("wpn_mp5_kurtz")) == 0 and len(m.made_from("wpn_fort")) == 0,
          "not a kit that makes a variant of the gun's own model")

    def kits(sec):
        return [(list(k.factions.values()), k.points, k.economies and list(k.economies.values()))
                for k in m.starting_kits(sec).values()]
    check(kits("wpn_pm") == [(["stalker", "bandit"], 90, None), (["dolg"], 120, None)],
          "new-game kits by price, factions in order: %s" % kits("wpn_pm"))
    check(kits("wpn_toz34") == [(["stalker", "bandit"], 650, [1])], "an economy lock: %s" % kits("wpn_toz34"))
    check(kits("wpn_knife") == [(FACTIONS, None, None)], "given free to every faction: %s" % kits("wpn_knife"))
    check(kits("wpn_mp5_kurtz") == [(["stalker", "bandit"], 400, None)],
          "the injector's items join the file's, factions in order: %s" % kits("wpn_mp5_kurtz"))
    check(kits("wpn_rpg7") == [(["stalker"], 300, [2, 3])] and kits("wpn_ak74") == [(FACTIONS, None, None)],
          "the injector's economies, and an item it gives free: %s %s" % (kits("wpn_rpg7"), kits("wpn_ak74")))
    check(kits("wpn_usp") == [], "not an item the injector takes out: %s" % kits("wpn_usp"))
    rk = lambda sec: [x.name for x in m.repair_kits(sec).values()]
    check(rk("wpn_ak74_pso") == ["Type C Cleaning Kit", "Type C Repair Kit"],
          "the kits of a gun's repair type (a combination's from its gun), each once: %s" % rk("wpn_ak74_pso"))
    check(rk("wpn_knife") == ["Sharpening Stones"] and rk("wpn_pm") == [] and rk("wpn_aps") == [],
          "a repair item that names the type; kits the game lacks, or no type, give none: %s %s %s"
          % (rk("wpn_knife"), rk("wpn_pm"), rk("wpn_aps")))
    wpo, g.zzzz_arti_jamming_repairs = g.zzzz_arti_jamming_repairs, None
    try:
        none = rk("wpn_ak74")
    except Exception as err:  # the guard is gone
        none = "error: %s" % str(err)[:60]
    g.zzzz_arti_jamming_repairs = wpo
    check(none == ["Type C Cleaning Kit"], "only _g's list without Weapon Parts Overhaul: %s" % none)
    # an unlocalizer (Modded Exes' configs\unlocalizers) makes a script's local one of its fields:
    # its functions then hold no upvalue of that name, and the field is read instead
    lua.execute(r"""
        local function unlocalized(mod, locals)
            local t = {}
            for k, v in pairs(mod) do t[k] = v end
            for k, v in pairs(locals) do t[k] = v end
            return t
        end
        UNLOC = { treasure_manager, zzzz_arti_jamming_repairs }
        treasure_manager = unlocalized(UNLOC[1], { map_tiers = UNLOC[1].set_random_stash(), blacklisted_maps = { lab = true } })
        function treasure_manager.set_random_stash() return treasure_manager.map_tiers end
        function treasure_manager.box_in_valid_map(lvl) return not treasure_manager.blacklisted_maps[lvl] end
        zzzz_arti_jamming_repairs = unlocalized(UNLOC[2], { toolkit_map = UNLOC[2].get_suitable_kit() })
        function zzzz_arti_jamming_repairs.get_suitable_kit() return zzzz_arti_jamming_repairs.toolkit_map end
    """)
    try:
        unloc = (odds("wpn_ak74_pso"), rk("wpn_ak74_pso"))
    except Exception as err:
        unloc = ("error: %s" % str(err)[:60], None)
    lua.execute("treasure_manager, zzzz_arti_jamming_repairs = UNLOC[1], UNLOC[2]")
    check(near(unloc[0], AK) and unloc[1] == ["Type C Cleaning Kit", "Type C Repair Kit"],
          "a local an unlocalizer made the script's field is read there: %s" % (unloc,))
    # camos: as the camo wheel lists them, each name once, discovered or not, with the factions
    # that carry the gun and can drop it in that camo, likeliest first
    camo = lambda sec: [(c.name, c.icon, c.required, c.locked, list(c.factions.values())) for c in m.camos(sec).values()]
    ak_c = camo("wpn_ak74_pso")
    check(ak_c == [("Base", "black", False, False, []), ("Tan", "tan", True, True, ["army", "stalker"]),
                   ("Woodland", "woodland", True, False, [])],
          "a gun's camos: discovered or not, the factions that carry it and drop the camo, the likeliest "
          "first; another gun's camo left out: %s" % ak_c)
    check(camo("wpn_mp5_kurtz") == [("Base", "black", False, False, [])] and camo("wpn_pm") == [],
          "a camo of two sections of one model named once; none for a gun without: %s %s"
          % (camo("wpn_mp5_kurtz"), camo("wpn_pm")))
    cs, g.z_3dss_gamma_camo_system = g.z_3dss_gamma_camo_system, None
    try:
        none = camo("wpn_ak74")
    except Exception as err:  # the guard is gone
        none = "error: %s" % str(err)[:60]
    g.z_3dss_gamma_camo_system = cs
    check(none == [], "no camos without the camo system: %s" % none)
    # R.I.S.K.: per family the stat with one enhancement on the gun as it ships, the worst bad roll
    risk = {r.family: (r.base, r.low, r.high, r.worst) for r in m.risk_enhancements("wpn_ak74").values()}
    fams = [r.family for r in m.risk_enhancements("wpn_ak74").values()]
    check(fams == ["fire_rate", "recoil", "weight", "damage"]
          and risk["fire_rate"] == (700, 712, 940, 460) and risk["weight"] == (3.3, 1.3, 1.3, 5.3)
          and risk["damage"] == (0, 2, 40, -40),
          "R.I.S.K. per family, in the card's order: the card value with its weakest and strongest good "
          "result and its worst bad one, an element of no strength left out; weight in kg (lighter is "
          "better); damage as its percent: %s" % risk)
    rec = risk.get("recoil")
    check(rec is not None and rec[1] == rec[2] and rec[1] > rec[0] and rec[3] is None,
          "recoil through the card's formula, no bad roll when there is none: %s" % (rec,))
    pm_fams = [r.family for r in m.risk_enhancements("wpn_pm").values()]
    check("recoil" not in pm_fams, "no recoil row for a gun without a recoil profile: %s" % pm_fams)
    looks = [(x.name, x.makes) for x in m.attachments("wpn_fort").kits.values()]
    check(looks == [("Fort kit", None)], "a kit that makes the same variant names nothing: %s" % looks)
    check(tuple(m.max_stat("wpn_toz34", "accuracy")) == (acc32(0.75, [-1.5]), acc32(0.75, [])) == (150, 49),
          "a percentage goes past 100 as on the card: %s" % (tuple(m.max_stat("wpn_toz34", "accuracy")),))
    check([x.name for x in m.attachments("wpn_toz34").scopes.values()] == ["PU"], "a scope named through scopes_sect")
    check(m.attachments("wpn_rpg7").builtin.scope and not att.builtin.scope and not att.builtin.suppressor,
          "a built-in scope is told apart from an attachable one")
    check([x.name for x in m.parts("wpn_ak74_pso").values()] == ["Barrel", "Bolt"],
          "parts of the gun a combination was made from, unknown parts left out: %s"
          % [x.name for x in m.parts("wpn_ak74_pso").values()])
    check(list(m.ammo_names("wpn_ak74").values()) == ["5.45 FMJ", "5.45x39 AP", "5.45 AP+"],
          "ammo names, short first, worn rounds left out (not an anomalous one), each once: %s"
          % list(m.ammo_names("wpn_ak74").values()))
    check(m.fire_modes("wpn_ak74") == "1 / A" and m.fire_modes("wpn_pm") == "1", "fire modes")
    check(m.has_stat_card("wpn_ak74") and m.has_stat_card("wpn_pm") and not m.has_stat_card("wpn_knife"),
          "a stat card for a gun, none for a knife (fake ammo), as in the inventory")
    check(m.description("wpn_ak74") == "A rifle." and m.description("wpn_pm") is None, "descriptions")
    # 0.995 * 100 is 99.5 in doubles, so the game's round_100 shows 0.995 kg as 1
    check([m.kg(x) for x in (0.995, 3.3, 1, 1.094, 1.096)] == [1, 3.3, 1, 1.09, 1.1],
          "weights rounded as the inventory shows them: %s" % [m.kg(x) for x in (0.995, 3.3, 1, 1.094, 1.096)])

    rows = [(r.stat, r.gr.value_functor and r.gr.value_functor[2]) for r in m.stat_rows(False).values()]
    check([s for s, _ in rows] == ["accuracy", "fire_rate", "ammo_mag_size", "speed", "reliability", "recoil"],
          "stat rows in the card's order: %s" % [s for s, _ in rows])
    alt = dict(rows)
    check(alt["speed"] == "standin_bspeed" and alt["reliability"] == "standin_reliability"
          and alt["recoil"] == "standin_recoil" and alt["accuracy"] == "standin_scale_100"
          and "fire_rate" in alt and alt["fire_rate"] == "prop_rpm", "stand-ins only where needed: %s" % alt)
    check(m.standin_scale_100(None, "wpn_ak74", "utils_ui", "prop_accuracry") == acc32(0.6, []) == 59,
          "accuracy for a section in the engine's float32, not the section's decimals (60)")
    pdm = f32(f32(0.93) + f32(-0.07))
    want_h = math.floor((max(0, (pdm - 2.1) / (0 - 2.1)) + max(0, (1.5 - 3) / (1 - 3))) / 2 * 100)
    got_h = m.standin_scale_100(None, "pdm_probe", "utils_ui", "prop_handling")
    check(got_h == want_h, "handling with the PDM in float32, a shipped upgrade added: %s, want %s" % (got_h, want_h))
    got_a = m.standin_scale_100(None, "pdm_probe", "utils_ui", "prop_accuracry")
    check(got_a == acc32(0.3, [-0.035]), "accuracy with a shipped upgrade's change added in float32: %s, want %s"
          % (got_a, acc32(0.3, [-0.035])))
    p = m.params("pdm_probe")
    check(p.rpm == 620 and abs(p.rad - f32(f32(f32(f32(0.3) * f32(math.pi)) / 180) + f32(f32(f32(-0.035) * f32(math.pi)) / 180))) == 0,
          "params: the card's sums as decimals, the dispersion in the engine's radians: rpm %s, rad %r" % (p.rpm, p.rad))
    q = m.params("pdm_probe")
    m.add_change(q, "up_sect_a2")
    check(q.ammo == "ammo_9x19" and q.rpm == 620 and q.PDM_disp_base == p.PDM_disp_base
          and q.rad == f32(p.rad + f32(f32(f32(-0.3) * f32(math.pi)) / 180)),
          "an added upgrade: its rounds replace the gun's, its dispersion added in float32: %s %r" % (q.ammo, q.rad))
    m.add_change(q, "up_sect_probe")
    check(q.rpm == 640 and q.PDM_disp_base == f32(p.PDM_disp_base + f32(-0.07)), "decimal sums and float32 PDM: %s %r"
          % (q.rpm, q.PDM_disp_base))
    check(m.standin_scale_100(None, "wpn_ak74", "utils_ui", "prop_other") == "scaled",
          "another scaled row: GAMMA's own function")
    cw = m.standin_outfit_property(None, "probe_suit", "additional_inventory_weight")
    check(cw == f32(f32(5.3) + f32(2)), "carry weight as the engine keeps it, a shipped upgrade in: %r" % cw)
    check(m.standin_outfit_property(None, "probe_suit", "other", "def") == "def", "other properties: utils_item's own")
    check(m.standin_outfit_property(None, "probe_suit_plain", "additional_inventory_weight") == f32(5.3),
          "a suit's own carry weight in float32 too")
    check(card("novice_outfit_b").get("additional_inventory_weight") == "+1.2 kg",
          "1.1 kg of carry weight reads 1.2 on the card, as for a live suit: %s"
          % card("novice_outfit_b").get("additional_inventory_weight"))
    # the carry-weight tag reads the card, to a tenth (5.3 kg in float32 shows 5.4), where
    # get_stats_string_value would round it up to a whole kilo
    cwt = m.ARMOR_TAGGERS[12]("probe_suit_plain")
    row = lua.globals().utils_ui.stats_table.outfit.additional_inventory_weight
    whole = lua.globals().utils_ui.get_stats_string_value(None, "probe_suit_plain", row, "additional_inventory_weight")
    check(cwt == "Weight Carried 5.4 kg" and whole[0] == "+6 kg",
          "the carry-weight tag as the card shows it, not as get_stats_string_value does: %s %s" % (cwt, whole))
    q = m.params("wpn_ak74")
    sp0 = m.CARD.speed(q)
    m.add_change(q, "up_sect_a2")
    check(sp0 == math.ceil(900 * 1.1 * 0.70) and m.CARD.speed(q) == math.ceil(900 * 1 * 0.70),
          "after a caliber conversion the speed is the new first round's: %s -> %s" % (sp0, m.CARD.speed(q)))
    q.zoom_cam_dispersion = -0.1
    check(m.CARD.recoil(q) == 1, "a zoom dispersion below zero: recoil control at the card's floor, 1: %s" % m.CARD.recoil(q))
    q.zoom_cam_dispersion = 0
    check(m.CARD.recoil(q) is None, "none at exactly zero (the card would divide by it)")
    q.condition_shot_dec, q.PDM_disp_base, q.control_inertion_factor = -0.0005, -1, 1.5
    check(m.CARD.reliability(q) == 105 and m.CARD.handling(q) == math.floor(((1 + 3.1 / 2.1 - 1) + 0.75) / 2 * 100 + 0),
          "reliability and handling past 100, as the card shows them: %s %s" % (m.CARD.reliability(q), m.CARD.handling(q)))
    live = dict((r.stat, r.gr.value_functor and r.gr.value_functor[2]) for r in m.stat_rows(True).values())
    check(live["speed"] == "get_weapon_bspeed", "a live weapon keeps the card's own functions")
    check(abs(m.standin_bspeed(None, "wpn_ak74") - 900 * 1.1 * 0.70 / 1000) < 1e-9, "bullet speed as Momopate's")
    check(abs(m.standin_reliability(None, "wpn_ak74") - (1 - 0.0005 - 0.99)) < 1e-12, "reliability as Momopate's")
    want = (1 / 0.5) * (1 / (3 * 0.25 + 0.1)) * 100
    check(abs(m.standin_recoil(None, "wpn_ak74") - want) < 1e-9, "recoil as Momopate's: %s" % m.standin_recoil(None, "wpn_ak74"))
    check(m.standin_recoil(None, "wpn_pm") is None, "no recoil entry: no value")

    # ArtiGrok Ballistics (stand-ins, ARTIGROK) and the ammo maker. Without them an anomalous
    # round turns up nowhere and the ammo maker's recipes count for nothing.
    m.reset()
    up = m.turns_up_as("ammo_9x18")
    check(not m.obtainable("ammo_545_ap_bad") and not (up and up.craft),
          "without the ammo maker its recipes are no crafting: %s" % (up and dict(up.items())))
    lua.execute(ARTIGROK)
    m.reset()
    g = lua.globals()
    grav = m.round_stats("ammo_545_ap_bad")
    eff = [(x.id, x.text) for x in grav.effects.values()]
    check(m.ap_of("ammo_545_ap_bad") == 32 and grav.ap == 32,
          "with ArtiGrok, AP as its tooltip shows it (32.6 rounded down): %s" % m.ap_of("ammo_545_ap_bad"))
    check(eff == [("st_arsenal_round_mutants", "+15%"), ("st_arsenal_round_giants", "+5%"),
                  ("st_arsenal_round_stalkers", "+10%"), ("st_arsenal_round_stopped", "-40%"),
                  ("st_arsenal_round_effect", "grav"), (None, "20% chance to stagger")],
          "a round's effects: its damage against mutants, pseudogiants and stalkers, when armor stops it, and its "
          "special effects, the second under the first's name: %s" % eff)
    buck = [(x.id, x.text) for x in m.round_stats("ammo_12x70_buck").effects.values()]
    check(buck == [("st_arsenal_round_effect", "3 burn stacks")] and len(m.round_stats("ammo_545").effects) == 0
          and len(m.round_stats("ammo_9x18").effects) == 0,
          "a second effect alone takes the name; a round at ArtiGrok's defaults, or one it does not list, has none: %s"
          % buck)
    calls = g.FALLOFF_CALLS
    last = lambda: tuple(calls[len(calls)][i] for i in range(1, 8))
    p = m.params("wpn_ak74")
    near, far = m.kept_at("ammo_545", 100, "wpn_ak74", p), m.kept_at("ammo_545", 1200, "wpn_ak74", p)
    check(near == 1 and far == round(1 / (1 + 205 * 0.05 * (0.125 / 0.95)), 3) == 0.426
          and last() == (1200, "wpn_ak74", 900, 1.1, 0.25, 900, 1),
          "ArtiGrok's falloff: all of it to 5 + 900 x 1.1 m, then less; from the gun's bullet speed, the round's and "
          "its air resistance: %s %s %s" % (near, far, last()))
    n = len(calls)
    check(m.kept_at("ammo_545_ap_bad", 1200, "wpn_ak74", p) == 1 and len(calls) == n,
          "a Grav round keeps all of it, without asking: %s" % m.kept_at("ammo_545_ap_bad", 1200, "wpn_ak74", p))
    m.kept_at("ammo_12x70_buck", 50, "wpn_saiga", m.params("wpn_saiga"))
    saiga = last()
    m.kept_at("ammo_545_alt", 50, "val_probe", m.params("val_probe"))
    val = last()
    m.kept_at("ammo_545", 50, "wpn_ak74_pso", m.params("wpn_ak74"))
    pso = last()
    p.bullet_speed = 1000
    m.kept_at("ammo_545", 50, "wpn_ak74", p)
    faster = last()
    check(saiga[1:] == ("wpn_saiga", 400, 1.425, 1.0, 400, 1.03) and val[1:] == ("val_probe", 300, 1, 0.05, 300, 1.03)
          and pso[1] == "wpn_ak74" and faster[2:7:3] == (1000, 900),
          "a suppressor built in (ArtiGrok's list, or silencer_status 1) boosts it; a combination asks as its gun; a "
          "gun made faster gives its speed and its section's: %s %s %s %s" % (saiga, val, pso, faster))
    check(m.kept_at("ammo_545", 100) is None and m.round_stats("ammo_545").kept[100] is None
          and [r.kept and round(r.kept, 3) for r in m.gun_rounds("wpn_ak74").values()] == [1, 1, 1, 1],
          "no gun, no falloff to tell (a round's page leaves it out); a gun's table has it: %s"
          % [r.kept for r in m.gun_rounds("wpn_ak74").values()])
    g.cxv_artigrok_bo.true_falloff = False
    check(round(m.kept_at("ammo_545_alt", 100, "wpn_ak74", p), 12) == 0.988235294118 == round(m.kept_at("ammo_545_alt", 100), 12),
          "its falloff off: GBO's, with a gun or without: %s" % m.kept_at("ammo_545_alt", 100, "wpn_ak74", p))
    a, b, gone = m.turns_up_as("ammo_545_ap_bad"), m.turns_up_as("ammo_9x18"), m.turns_up_as("ammo_gone")
    check(bool(a and a.craft and b and b.craft) and gone is None and m.obtainable("ammo_545_ap_bad"),
          "the ammo maker's recipes are crafting, ArtiGrok's numbered one for its round; a round the game lacks is "
          "none: %s %s %s" % (a and dict(a.items()), b and dict(b.items()), gone))
    lua.execute("cxv_artigrok_bo, cxv_ammo_stats_tbl, ammo_maker, workshop_autoinject = nil, nil, nil, nil")
    m.reset()

    # the jacket as Full Upgrades rewrites it: a1 (opening c) and c1 each a group of its own; c1,
    # reached both ways, counts once, so psi fully upgraded stays 19 (24 with c1 twice)
    sections["novice_outfit"]["upgrades"] = "up_gr_fu_j_a1, up_gr_fu_j_c1"
    psi = tuple(m.max_stat("novice_outfit", "telepatic_protection") or ())
    sections["novice_outfit"]["upgrades"] = "up_gr_j_a, up_gr_j_b"
    check(psi == (19, 0), "Full Upgrades' rewrite of a jacket: each upgrade once: %s" % (psi,))

    # reset() forgets the guns' maxima too: a changed config reads anew after it
    ak = sections["wpn_ak74"]
    keep_rpm = ak["rpm"]
    before = tuple(m.max_stat("wpn_ak74", "fire_rate"))
    ak["rpm"] = str(float(keep_rpm) + 100)
    m.reset()
    after_reset = tuple(m.max_stat("wpn_ak74", "fire_rate"))
    ak["rpm"] = keep_rpm
    m.reset()
    check(after_reset == (before[0] + 100, before[1] + 100) and tuple(m.max_stat("wpn_ak74", "fire_rate")) == before,
          "a reset forgets the maxima: %s, then %s" % (before, after_reset))

    # and what an upgrade opens, what a group holds, what an upgrade's section mounts, and what
    # fighters' guns come with
    def after(sec, key, value, ask):
        was = ask()
        keep, sections[sec][key] = sections[sec][key], value
        m.reset()
        now = ask()
        sections[sec][key] = keep
        m.reset()
        return was, now, ask()
    tree = lambda gun: [u.ps for gr in m.upgrade_tree(gun).values() for u in gr.values() if u is not None and hasattr(u, "ps")]
    fits = lambda gun: [x.sec for x in m.attachments(gun).launchers.values()]
    opens = after("up_a1", "section", "up_none", lambda: tree("wpn_ak74"))
    holds = after("up_gr_mp5", "elements", "", lambda: tree("wpn_mp5"))
    gl = after("up_sect_mp5_gl", "grenade_launcher_status", "0", lambda: fits("wpn_mp5"))
    comes = after("wpn_ak74", "silencer_status", "0", lambda: [c.faction for c in m.mounted_on("wpn_sil").values()])
    check(all(x[0] == x[2] and x[0] != x[1] for x in (opens, holds, gl, comes)),
          "a reset forgets the upgrades and what fighters' guns come with: %s %s %s %s" % (opens, holds, gl, comes))

    # what a load costs the engine: its configs (25,000 sections in GAMMA) walked once, a section
    # without an icon asked for that only, an upgrade read once for all the guns that take it, a
    # fighter's gun once for each wish of a loadout line, a trader's hide list never read through
    lua.execute('''
        ASKED, WALKS, SAVED = {}, 0, { ini_sys.r_string_ex, ini_sys.section_for_each, ini_file }
        ini_sys.r_string_ex = function(self, sec, key)
            local k = sec .. "|" .. key
            ASKED[k] = (ASKED[k] or 0) + 1
            return SAVED[1](self, sec, key)
        end
        ini_sys.section_for_each = function(self, fn) WALKS = WALKS + 1; return SAVED[2](self, fn) end
        ini_file = function(name)
            local o = SAVED[3](name)
            local line = o.r_line_ex
            if line then
                o.r_line_ex = function(self, sec, ...)
                    ASKED[name .. "|" .. sec] = (ASKED[name .. "|" .. sec] or 0) + 1
                    return line(self, sec, ...)
                end
            end
            return o
        end''')
    keep = sections["wpn_fort"]["upgrades"]
    sections["wpn_fort"]["upgrades"] = "up_gr_a, up_gr_b"
    m.reset()
    m.build()
    asked = dict(g.ASKED.items())
    bare = sorted(k for k in asked if k.endswith("|kind") and sections[k[:-5]] is not None
                  and sections[k[:-5]]["inv_grid_x"] is None)
    walks_build = g.WALKS
    for s in list(SECTIONS):
        if m.entry_for(s) is not None:
            m.upgrade_tree(s)
            m.attachments(s)
    asked = dict(g.ASKED.items())
    ups = {k: n for k, n in asked.items() if n > 1 and k.split("|")[1] in ("elements", "effects", "property")}
    twice = asked.get("up_sect_mp5_gl|silencer_status")
    before_npc = asked.get("wpn_ak74|silencer_name", 0)
    m.carriers("wpn_ak74")
    npc = dict(g.ASKED.items()).get("wpn_ak74|silencer_name", 0) - before_npc
    m.obtainable("wpn_ak74")
    m.sold_by("wpn_knife2")
    asked = dict(g.ASKED.items())
    listed = {k: n for k, n in asked.items() if "trade_a.ltx|" in k}
    lua.execute("ini_sys.r_string_ex, ini_sys.section_for_each, ini_file = SAVED[1], SAVED[2], SAVED[3]")
    sections["wpn_fort"]["upgrades"] = keep
    m.reset()
    check(walks_build == 1 and g.WALKS == 1 and bare == [],
          "the configs are walked once, a section without an icon asked for nothing else: %s, %s walks; %s"
          % (walks_build, g.WALKS, bare[:5]))
    check(ups == {} and twice == 1, "an upgrade and its group are read once, whichever guns take them: %s %s" % (ups, twice))
    check(npc == 1, "a fighter's gun is read once for the same wish of three ranks' lines: %s" % npc)
    check(listed != {} and not any("trade_sell" in k for k in listed),
          "a trader's hide list is asked, not read through: %s" % listed)

    # a scoped combination's weight as 3DSS's add_scope_weight sets it: the gun's inv_weight, the
    # scope's and its upgrades', whatever the combination's own says (wpn_ak101_1p29's 4.4 holds
    # the 1P29 already, wpn_ak101_camo_1p29's 3.6 leaves it out); a gun as it is; without 3DSS the
    # combination's own
    lua.execute('''
        add_scope_weight = {}
        function add_scope_weight.get_parent_and_scope(wpn_section)
            if not wpn_section then return end
            local parent_section = ini_sys:r_string_ex(wpn_section, "parent_section")
            local scope_section
            if parent_section and parent_section ~= wpn_section then
                scope_section = wpn_section:gsub(parent_section .. "_", "")
            end
            return parent_section or wpn_section, scope_section
        end''')
    wt = {sec: m.kg(m.weight(sec)) for sec in ("wpn_ak101", "wpn_ak101_1p29", "wpn_ak101_camo_1p29")}
    lua.execute("add_scope_weight = nil")
    own = {sec: m.kg(m.weight(sec)) for sec in ("wpn_ak101_1p29", "wpn_ak101_camo_1p29")}
    check(wt == {"wpn_ak101": 3.6, "wpn_ak101_1p29": 4.4, "wpn_ak101_camo_1p29": 4.55}
          and own == {"wpn_ak101_1p29": 4.4, "wpn_ak101_camo_1p29": 3.6},
          "a scoped gun's weight as 3DSS sets it, the gun's, the scope's and its upgrades'; without 3DSS its "
          "own: %s %s" % (wt, own))

    # icons as the inventory's cells take them: the texture rectangle from get_item_axis's
    # unpacked form, which an HQ icon pack hooks (LEWD StG44's zzz_hqicons hands its 360-texel
    # area there, and its table form stays the grid's), drawn at the grid's size
    tex, a = m.icon("wpn_pm")
    check(tex == "ui\\ui_icon_equipment" and (a.x1, a.y1, a.w, a.h, a.cw, a.ch) == (0, 0, 100, 50, 100, 50),
          "a plain icon: the grid's rectangle, at its size: %s %s" % (tex, a and (a.x1, a.y1, a.w, a.h, a.cw, a.ch)))
    lua.execute('''
        local texture, axis = utils_xml.get_icons_texture, utils_xml.get_item_axis
        HQ = { texture, axis }
        utils_xml.get_icons_texture = function(sec)
            if sec == "wpn_pm" then return "ui\\\\lewd\\\\792x33_mh_hqi" end
            return texture(sec)
        end
        utils_xml.get_item_axis = function(sec, grid, unpacked)
            if sec == "wpn_pm" and unpacked then return 0, 0, 360, 360 end
            return axis(sec, grid, unpacked)
        end''')
    tex, a = m.icon("wpn_pm")
    check(tex == "ui\\lewd\\792x33_mh_hqi" and (a.x1, a.y1, a.w, a.h, a.cw, a.ch) == (0, 0, 360, 360, 100, 50),
          "an HQ icon: its whole area, drawn at the grid's size: %s %s" % (tex, a and (a.x1, a.y1, a.w, a.h, a.cw, a.ch)))
    lua.execute("utils_xml.get_icons_texture, utils_xml.get_item_axis = HQ[1], HQ[2]")
    print("\n%d failed" % len(fails))
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
