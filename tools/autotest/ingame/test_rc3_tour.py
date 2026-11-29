"""rc3 screenshot tour (OWNER 11-29 06:3x UTC, B #188: "test and send screenshots of the user facing stuff once the
release candidate is built"; worker-rules RC3 EXCEPTION: ONE tour on the rc3 kit). Not a row test: it proves nothing by
itself. Each test sets one user-facing thing up through the bridge only, then keeps a framebuffer shot (the bridge's
`shot`, docs/playtest.md "Commands") of BOTH games as `<nn>-<item>-<host|join>.png` in the tour folder for a person to
look at. Every test ends NO-REF (`pair.unproven`): never a PASS, there is no reference.

Run (only with the switch; every other run deselects these tests: bt_plugin _deselect_needs_env):
  python -I -m pytest tools/autotest/ingame/test_rc3_tour.py --lanes L --expect-commit <sha> --no-smoke-gate
      --env BT_RC3_TOUR=1 --out <dir> --deadline-min 55
Tour folder: BT_RC3_SHOTS (the pytest process's env), else coord-multiplayer/offline/rc3-shots beside the repo.
A list of every shot (item, game, scene, frame, notes) goes to <folder>/manifest.jsonl.

host / join: the lane runs its own coop_server (lane-server.txt, docs/ingame-tests.md "Running"); both games join it.
Game A is named "host" and game B "join"; A is P1 (test_lift_317: A logs "our Link lifted P2's copy", B "P1 lifts our
Link").

A framebuffer shot leaves out Longshot's ImGui overlay (docs/ingame-tests.md "Judging"): only the overlay's fallback
map arrows are drawn there now; name tags (the game's balloons, test_regress_ui), map icons (game panes,
test_map_icons), the party HUD (test_party_hud), the - menu's co-op tabs (test_menu_pages), the typing banner
(test_typing_blink) are game panes and show in it.

Not in this tour (no bridge set-up cited for the default Kakariko boot; the report lists them as NOT SHOWN): voice
"♪" / mute "×" (needs a mic), Let in (needs a join request), in-game Host a game -> Hosting view (needs the
--host-in-game boot), split-screen local co-op (its own launcher), the Players page (F6 is read by
KeyDown polling, coop_hookshot.cpp:2022, not hos_coop_key: the bridge `key F6` never reaches it, rc3 run), stunned enemies, fairy magic, PvP hits, bomb share,
Epona.
"""
import json
import math
import os
import shutil

import pytest

from test_hair_link import RED                      # 0xDD4527: test_hair_link's hair red
from test_leather_link import GOLD                  # "FFD700": test_leather_link's leather gold
from test_lift_317 import LIFT_FRAMES, NEAR_M, PRESS_FRAMES   # the lift's wait, distance, press (cited there)
from test_map_icons import CLOSE_WAIT, ENTRANCE as DEKU_ENTRANCE, MAP_FLAG, OPEN_WAIT, SCENE as DEKU
from test_menu_pages import MINUS_OPEN_FRAMES, close_menu, open_page, page_shown
from test_rows import face_each_other, need_child_in_play, place_in_front
from test_typing_blink import SHOW_FRAMES, open_box, type_text
import pair as P
from test_vest_link import YELLOW                   # 0xFFD000: test_vest_link's vest yellow
from test_gear import GATE as WELL_SIDE, SCENE_CHILD   # "Kakariko_WellSide" in "KakarikoVillage_Child": the rows' warp

TOUR = "BT_RC3_TOUR=1"            # (a pytest-only switch, as test_probe_navi_316's BT_PROBE_NAVI)
HERE = os.path.dirname(os.path.abspath(__file__))
SHOTS = os.environ.get("BT_RC3_SHOTS") or os.path.normpath(
    os.path.join(HERE, "..", "..", "..", "..", "coord-multiplayer", "offline", "rc3-shots"))
ROLE = {"A": "host", "B": "join"}

# hookshot/src/coop_look.h:97-99 kDarkNaviBody / Glow / Wings (coop_look_menu.cpp NaviPresetText: "Dark" = these three)
DARK_NAVI = {"navi_body": "2A1050", "navi_glow": "E0206A", "navi_wings": "B8C4D8"}
# lichii/hook/coop_enemy_forms.h:95 HoldToggle::kHoldMs 500 (wall ms of SteadyMs, coop_hookshot.cpp:4166 OnPad): a
# 45-frame stepped hold is >= 1.5 s of game time and never shorter in wall time than its frames at 30 fps.
FORM_HOLD = 45
FORM_LIVE = r"coop: enemy form: CoopForm_Stalchild is live"     # coop_enemy_forms_game.cpp:351 (Say prefix :101)
FORM_WAIT = 300
CHAT_IN = 60          # frames after B's `act chat` (queued, docs/playtest.md act) for A's talk window to open
HISTORY_KEY = "H"     # coop_hookshot.cpp:1449 HistoryKey (default 'H')
SETTLE = 30           # frames after a look / wear before the shot (test_look.py SETTLE)
LOOK_SETTLE = 120     # frames for a look part to reach the other game (test_hair_link waits by log; a shot only here)

# The meeting spot (B #190 10:40, native-player-0121-8.md:50-59): the boot place is Kakariko's entrance gate
# (lichii/hook/coop_start_points.inc:92, -119.77 96.63 58.70), where the gate soldier's 31-39 s talk event ran on both
# games in the rc4 tour ('our Link's event ended after 38.8 s', A 5845/6496/7032) and hid every copy ('our cutscene').
# The well side (coop_start_points.inc:95, -5.78 85.19 44.20; test_gear's warp) is ~114 m from it and ~74 m from
# Npc_Hylia_Soldier_003 (test_native_body_probe.NPC_ROMFS -47.4 109.7 -11.5).
WELL = (-5.78, 44.20)     # (x, z) of the well side's start
WELL_Y = 85.19            # its height (coop_start_points.inc:95)
WELL_NEAR_M = 15.0        # a Link this near the well side's start (flat) is there; else both games go there
B_SIDE_M = 3.0            # B is placed this far -x of the start, facing -x (two Links never on one spot)
# The well's hole is at +x of the start: rc8 tour, B placed at -2.78 85.19 44.20 (3 m +x) fell into BottomOfTheWell
# every test (rc8-shots-run game-out-B.txt.4:4763 'test place -2.78 85.19 44.20: done' -> :4775 BottomOfTheWell), A at
# the start itself stayed. So B goes 3 m -x and FACES -x: face_each_other / place_in_front put A ahead of B along
# B's facing, i.e. further from the hole.
AWAY_X = -20.0            # B faces the point (start x + AWAY_X, start z): -x


def need_here(pair):
    """need_child_in_play, then both games at the well side. In another scene: the warp there. Already in child
    Kakariko: `place` (rc6 tour: a warp to the scene a game is in moves nothing, B game-out-B.txt:5296-5297 'test warp to
    KakarikoVillage_Child (start Kakariko_WellSide) ... done after 0.0 s, Link at -119.01 58.63', the gate). B's
    place is taken again after either."""
    need_child_in_play(pair)
    away = [x for x in ("A", "B") if (lambda s: (s.get("scene") or "") != SCENE_CHILD or not s.get("pos") or math.hypot(
        s["pos"][0] - WELL[0], s["pos"][2] - WELL[1]) > WELL_NEAR_M)(pair.state(x))]
    if not away:
        return
    if any((pair.state(x).get("scene") or "") != SCENE_CHILD for x in ("A", "B")):
        pair.warp_both(SCENE_CHILD, entrance=WELL_SIDE)
    pair.act("A", "place %.2f %.2f %.2f" % (WELL[0], WELL_Y, WELL[1]))
    pair.act("B", "place %.2f %.2f %.2f" % (WELL[0] - B_SIDE_M, WELL_Y, WELL[1]))
    pair.act("B", "face %.2f %.2f" % (WELL[0] + AWAY_X, WELL[1]))
    pair.step_both(30)
    _home.clear()
    need_child_in_play(pair)
    for x in ("A", "B"):
        pos = pair.state(x).get("pos")
        assert pos and math.hypot(pos[0] - WELL[0], pos[2] - WELL[1]) <= WELL_NEAR_M, (
            "%s not at the well side after place: %s" % (x, pos))
    still_here(pair, "after the well-side place")


def still_here(pair, when):
    """Both games still in child Kakariko (a place into the well's hole loads BottomOfTheWell: rc8 tour); else a
    SetupFail naming the game and its scene (the next test's need_here warps it back)."""
    for x in ("A", "B"):
        sc = pair.state(x).get("scene") or ""
        if sc != SCENE_CHILD:
            raise P.SetupFail("%s left %s %s: now in %s" % (x, SCENE_CHILD, when, sc))


_home = {}            # B's boot place, taken once: face_each_other moves B SIDE/2 left each call


def _manifest(row):
    os.makedirs(SHOTS, exist_ok=True)
    with open(os.path.join(SHOTS, "manifest.jsonl"), "a", encoding="utf-8") as f:
        f.write(json.dumps(row) + "\n")


def snap(pair, nn, item, games=("A", "B")):
    """The bridge `shot` of each game in `games`, copied to <SHOTS>/<nn>-<item>-<host|join>.png."""
    os.makedirs(SHOTS, exist_ok=True)
    for x in games:
        if x not in pair.c:
            continue
        r = pair.call(x, "shot", name="rc3-%02d-%s-%s" % (nn, item, x))
        dst = os.path.join(SHOTS, "%02d-%s-%s.png" % (nn, item, ROLE[x]))
        shutil.copy2(r["path"], dst)
        st = pair.state(x)
        _manifest({"nn": nn, "item": item, "game": x, "role": ROLE[x], "png": dst, "scene": st.get("scene"),
                   "frame": st.get("frame"), "menu": page_shown(st), "players": len((st.get("coop") or {}).get("players") or [])})
        pair.notes.append("shot %s" % dst)


def done(pair):
    pair.unproven("rc3 tour: shots for a person to look at (%s)" % SHOTS)


def home_b(pair):
    """B back on its boot place (taken the first time), so face_each_other starts from the same spot each test."""
    s = pair.state("B")
    if not _home:
        _home.update(pos=s["pos"], facing=s["facing"])
    px, py, pz = _home["pos"]
    pair.act("B", "place %.2f %.2f %.2f" % (px, py, pz))
    yaw = math.radians(_home["facing"])
    pair.act("B", "face %.2f %.2f" % (px + 2.5 * math.sin(yaw), pz + 2.5 * math.cos(yaw)))
    pair.step_both(10)


def facing(pair):
    """Both Links placed facing each other. A failed camera / on-screen check (face_each_other's SetupFail: the other
    Link not found on a screen) is NOTED and the test shoots anyway (B #190 10:24: rc4's invisible copy stopped 7 look
    tests at this set-up, no shot; a person must see what the player sees). need_child_in_play still stops the test."""
    need_here(pair)
    home_b(pair)
    try:
        face_each_other(pair)
    except P.SetupFail as e:
        pair.notes.append("facing set-up not met, shot anyway: %s" % e)
    still_here(pair, "after the facing set-up")


def back_to(pair, x, other):
    """x turns its back to `other` ('face X Z' at the point mirrored through x: test_rows.place_in_front's face line),
    so other's camera behind its own Link sees x's back (rc3 06/07: facing each other hid B's shield)."""
    s, o = pair.state(x), pair.state(other)
    (px, py, pz), (ox, _, oz) = s["pos"], o["pos"]
    pair.act(x, "face %.2f %.2f" % (2 * px - ox, 2 * pz - oz))
    pair.step_both(10)


def look(pair, x, key, value):
    r = pair.act(x, "menu look %s=%s" % (key, value))      # coop_pause.cpp:2738 TestMenu "look " (not tunic)
    assert r.get("ok", True), "%s refused 'menu look %s=%s': %s" % (x, key, value, r)


MARKS = (pytest.mark.look, pytest.mark.needs_env(TOUR))


def tour(budget):
    def wrap(fn):
        for m in MARKS + (pytest.mark.budget(budget), pytest.mark.row("rc3 tour (B #188): " + (fn.__doc__ or fn.__name__))):
            fn = m(fn)
        return fn
    return wrap


@tour(180)
def test_01_native_link_default_and_party_hud(pair):
    """the other player's Link (native Player) with the kit's default look + name tag + party HUD, each game"""
    with pair.setup():
        facing(pair)
    pair.step_both(SETTLE)
    snap(pair, 1, "other-link-default-tag-hud")
    pair.step_both(6)
    snap(pair, 2, "other-link-default-6f-later")
    done(pair)


@tour(240)
def test_03_looks_hair_vest_leather(pair):
    """B wears hair red, vest yellow, leather gold (Snail-style two-colour tunic + hair, row 293); A sees them"""
    with pair.setup():
        facing(pair)
        look(pair, "B", "hair", "%06X" % RED)
        look(pair, "B", "link_vest", "%06X" % YELLOW)
        look(pair, "B", "link_leather", GOLD)
    try:
        pair.step_both(LOOK_SETTLE)
        snap(pair, 3, "look-hair-vest-leather")
    finally:
        for k in ("hair", "link_vest", "link_leather"):
            look(pair, "B", k, "none")
        pair.step_both(LOOK_SETTLE)
    snap(pair, 4, "look-back-to-default")
    done(pair)


@tour(240)
def test_05_dark_navi(pair):
    """B's Navi preset Dark (row 316): indigo body, pale wings, on B and on A's view of B"""
    with pair.setup():
        facing(pair)
        for k, v in DARK_NAVI.items():
            look(pair, "B", k, v)
    try:
        pair.step_both(LOOK_SETTLE)
        snap(pair, 5, "dark-navi")
    finally:
        for k in DARK_NAVI:
            look(pair, "B", k, "none")
        pair.step_both(SETTLE)
    done(pair)


@tour(240)
def test_06_shields(pair):
    """B wears the Hylian Shield, then the Deku Shield (row 320): on its back on A's screen"""
    with pair.setup():
        facing(pair)
        was = (pair.state("B").get("equips") or {}).get("shield") or "none"   # (put back after: later tests' look)
        for sh in ("Weapon_Shield_Hylian", "Weapon_Shield_Deku"):     # scenarios gear-parts.A.txt:11, gear-shield-lost.A.txt:30
            pair.give("B", sh)
        back_to(pair, "B", "A")
    for n, sh in ((6, "Weapon_Shield_Hylian"), (7, "Weapon_Shield_Deku")):
        pair.act("B", "wear shield %s" % sh)
        pair.step_both(SETTLE)                                        # docs/testing.md:428: dress after a wear and ~30 ticks
        pair.act("B", "dress shield")
        pair.step_both(LOOK_SETTLE)
        snap(pair, n, "shield-%s" % sh.split("_")[-1].lower())
    pair.act("B", "wear shield %s" % was)                             # ('wear head none' form: docs/testing.md:428)
    pair.step_both(SETTLE)
    pair.act("B", "dress shield")
    pair.step_both(SETTLE)
    done(pair)


@tour(240)
def test_08_lift_young_link(pair):
    """A lifts B's young Link (puppet-carry-0121: Ruto's carried pose on A's screen)"""
    with pair.setup():
        need_here(pair)
        home_b(pair)
        place_in_front(pair, "A", of="B", dist=NEAR_M)
    pair.press("A", ["A"], frames=PRESS_FRAMES)
    pair.step_both(LIFT_FRAMES)
    snap(pair, 8, "lift-young-link")
    pair.press("A", ["A"], frames=PRESS_FRAMES)                       # put down (checklist rc2 1.2: lift, walk, put down)
    pair.step_both(LIFT_FRAMES)
    snap(pair, 9, "lift-put-down")
    done(pair)


@tour(300)
def test_10_enemy_form_stalchild(pair):
    """B holds D-pad Down: Stalchild form (row 342), its hearts on the HUD; hold again: Link back"""
    with pair.setup():
        facing(pair)
    pair.press("B", ["DOWN"], frames=FORM_HOLD)                      # bridge input names: docs/playtest.md input
    pair.step_other("B", FORM_WAIT)                                   # (kMakeMs 4000 wall ms, coop_enemy_forms.h:325:
    pair.step_other("A", FORM_WAIT)                                   #  B runs alone first, then A the same frames)
    try:                                                              # (no line: shot anyway, the picture says what is there)
        pair.expect_log("B", FORM_LIVE, max_frames=FORM_WAIT)
    except AssertionError as e:
        pair.notes.append("B: %s" % e)
    pair.step_both(SETTLE)
    snap(pair, 10, "stalchild-form")
    pair.step_both(330)                                               # checklist: STAYS it past 10 s (11 s at 30 fps)
    snap(pair, 11, "stalchild-form-10s")
    pair.press("B", ["DOWN"], frames=FORM_HOLD)
    pair.step_both(LOOK_SETTLE)
    snap(pair, 12, "stalchild-back-to-link")
    done(pair)


@tour(240)
def test_13_chat_window_typing_history(pair):
    """chat (row 340): B's line in A's NPC-style talk window; typing '…' (row 341); H history"""
    with pair.setup():
        facing(pair)
    pair.act("B", "chat hi from join")                               # docs/testing.md `chat` (sent as the chat box)
    pair.step_both(CHAT_IN)
    snap(pair, 13, "chat-talk-window")
    pair.step_both(300)
    snap(pair, 14, "chat-window-closed-by-itself")
    open_box(pair, "B")                                               # T (test_typing_blink OPEN_KEY)
    type_text(pair, "B", "typing")
    pair.step_both(SHOW_FRAMES)
    snap(pair, 15, "typing-icon")
    pair.key("B", "Esc")
    pair.step_both(SETTLE)
    r = pair.key("A", HISTORY_KEY)
    pair.notes.append("A history key: %s" % r)
    pair.step_both(CHAT_IN)
    snap(pair, 16, "chat-history-H", games=("A",))
    open_box(pair, "A")
    type_text(pair, "A", "my line")
    pair.key("A", "Enter")
    pair.step_both(CHAT_IN)
    snap(pair, 17, "chat-own-line-you")
    done(pair)


PAGES = ("main", "join", "host", "settings", "customize", "commands", "local", "find")   # coop_testinput kMenuPages


@tour(900)
def test_18_coop_tabs(pair):
    """- menu Multiplayer tab pages (rows 338/339/339b): title, cards, footer, background; on each game"""
    with pair.setup():
        need_here(pair)
    for i, page in enumerate(PAGES):
        try:
            for x in ("A", "B"):
                try:
                    open_page(pair, x, page)
                except (AssertionError, P.SetupFail) as e:          # (rc3: A's main page never came; shot what is there)
                    pair.notes.append("%s %s: %s" % (x, page, e))
            pair.step_both(SETTLE)
            snap(pair, 18 + i, "tab-%s" % page)
        finally:
            shut_menus(pair)
    done(pair)


def shut_menus(pair):
    """Every game's co-op page shut (test_menu_pages.close_menu); a miss is noted, the tour goes on."""
    for x in ("A", "B"):
        try:
            if page_shown(pair.state(x)):
                close_menu(pair, x)
        except AssertionError as e:
            pair.notes.append("%s: menu not shut: %s" % (x, e))


@tour(600)
def test_27_map_icons(pair):
    """map icons (map-icons-0121, row 311 turn, row 295 page not blank): minimap and Map page, each game"""
    shut_menus(pair)
    with pair.setup():
        pair.warp_both(DEKU, DEKU_ENTRANCE)
        for x in ("A", "B"):
            pair.flag(x, MAP_FLAG, 1)
    place_in_front(pair, "B", of="A", dist=6.0)                      # (one start for both: B 6 m in front, apart on the map)
    pair.step_both(60)                                                # test_map_icons: 'wait 60; mark mini-1'
    snap(pair, 27, "minimap-icons")
    for n, x in ((28, "A"), (29, "B")):
        pair.press(x, ["MINUS"], frames=8)
        pair.step_both(OPEN_WAIT)
        snap(pair, n, "map-page-icons", games=(x,))
        pair.press(x, ["B"], frames=8)
        pair.step_both(CLOSE_WAIT)
    try:
        pair.warp_both(SCENE_CHILD, entrance=WELL_SIDE)
    except Exception as e:                                            # (the lane's recovery warps back anyway)
        pair.notes.append("warp back: %s" % e)
    done(pair)



# Row 346 (owner, rc3: after a Mods-tab seed + Start Squadala only the Characters tab showed and a swap failed; fix
# rando-revert-0121 a7a874a99 + c33151b6e). The tour's boot has no seed (the seed set-up is test_charpage's own
# needs_env boot): this shows the other half on the rc4 kit: the - menu strip with the Characters tab AND the co-op
# tabs, and a swap that changes the look on both games. The Characters page's own pick keys are not cited anywhere,
# so the swap is the pick's saved Int (test_levitate: 'setflag CharacterMenu_SelectedCharacter 10' = Impa, wait 900).
from test_chartab import WAIT as CS_WAIT                                         # noqa: E402 (150 frames, cited there)
from test_levitate import CHAR_FLAG, CHAR_WAIT, IMPA                          # noqa: E402


def to_characters_page(pair, x):
    """MINUS (the - menu on Map), L x3 (Threads of Time, Key Items, the Characters page): test_chartab.to_customize's
    path without its X (coop_pause_tab.h GameMinusCategory)."""
    pair.press(x, ["MINUS"])
    pair.step_both(CS_WAIT)
    for _ in range(3):
        pair.press(x, ["L"])
        pair.step_both(CS_WAIT)


@tour(600)
def test_30_characters_swap(pair):
    """row 346: - menu strip shows Characters + the co-op tabs; a Characters swap (Impa) changes B's look on both games"""
    was = None
    with pair.setup():
        shut_menus(pair)
        facing(pair)
    try:
        to_characters_page(pair, "B")
        snap(pair, 30, "characters-page-tabs")
        pair.press("B", ["MINUS"])                                 # (test_chartab.leave_menu: MINUS shuts, 180 frames)
        pair.step_both(180)
        pair.until("B back in play after the - menu", lambda: pair.in_play(pair.state("B")), max_frames=600)
        was = pair.flag_read("B", CHAR_FLAG).get("value")
        snap(pair, 31, "characters-before-swap")
        pair.flag("B", CHAR_FLAG, IMPA)
        got = pair.flag_read("B", CHAR_FLAG).get("value")
        pair.notes.append("B %s %s -> %s (asked %d)" % (CHAR_FLAG, was, got, IMPA))
        pair.step_both(CHAR_WAIT)
        snap(pair, 32, "characters-swap-impa")
    finally:
        try:
            shut_menus(pair)
            if was is not None and was != IMPA:
                pair.flag("B", CHAR_FLAG, was)
                pair.step_both(CHAR_WAIT)
                snap(pair, 33, "characters-back")
        except Exception as e:
            pair.notes.append("characters way back: %s" % e)
    done(pair)


# rc5 additions (B #190 09:54: "rc5 tour must include ... Mods tab Full shuffle preset, a boss copy on the non-owner,
# hit flash on an enemy copy"; Navi halo per player = test_05: A keeps the default glow, B wears Dark).
# Mods tab: the - menu opens on Map (test_chartab.to_customize); co-op's tabs sit right of Map in the order Multiplayer,
# Lobby, Mods (hookshot/src/coop_pause_tab.h:73-76 kMinusTabNames), and L / R change the tab (docs/hookshot.md "Their
# page"), so R x3 from Map is the Mods tab, its page = its list (CoopModsTab::View). The bridge has no Mods page word
# (coop_testinput.h kMenuPages) and the Randomizer -> Settings -> preset rows' places are not cited: the preset pick
# itself is NOT SHOWN, the tab's list (Randomizer among the mods) is.
@tour(300)
def test_34_mods_tab(pair):
    """Mods tab (rows 346, rando-preset-0121): the - menu's Mods tab page with its list, on each game"""
    with pair.setup():
        shut_menus(pair)
        need_here(pair)
    try:
        for x in ("A", "B"):
            pair.press(x, ["MINUS"])
            pair.step_both(CS_WAIT)
            for _ in range(3):
                pair.press(x, ["R"])
                pair.step_both(CS_WAIT)
        snap(pair, 34, "mods-tab")
    finally:
        for x in ("A", "B"):
            try:
                pair.press(x, ["MINUS"])
                pair.step_both(180)
                pair.until("%s back in play after the - menu" % x, lambda: pair.in_play(pair.state(x)), max_frames=600)
            except Exception as e:                                   # (the next test's set-up shuts menus again)
                pair.notes.append("%s: - menu not shut: %s" % (x, e))
    done(pair)


# Boss copy + hit flash (rows 347 boss-smooth, 349 hit-fx). GohmaStage's own start (coop_start_points.inc:48) through
# test_boss_shots.warp_in (arrive_in_event) + fight_ready (the intro over, play UI up on both). The owner is the game
# whose log says 'native boss sync on (..., ours)', the other 'a copy' (boss_lines.sync_re; a default-boot log line,
# boss_lines.py:6-7). Hits: the bridge's `hit NAME N` (docs/playtest.md:472, coop_objects.cpp 'test hit'): N life
# through the game's own Life step. Whether that step also sets the model's red damage colour (+0x20, the flash
# hit-fx-349 sends) is NOT cited: a shot with no red on either game is 'NOT SHOWN (bridge hit)', not a game BUG.
from test_boss_shots import fight_ready, warp_in   # noqa: E402
import boss_lines as BL                            # noqa: E402

GOHMA_STAGE, GOHMA = "GohmaStage", "Enemy_DungeonBoss_Gohma"   # coop_start_points.inc:48; test_boss_away.GOHMA
RC5 = "BT_RC5_TOUR=1"                                           # (the rc5 tour's extra switch)
FLASH_AT = (2, 6, 12)                                           # frames after a hit: the flash's few frames (shots only)


def owner_of(pair, boss, pos):
    got = {x: ("ours" if pair.log[x].find(BL.sync_re(boss, "ours"), pos=pos[x]) else
               "a copy" if pair.log[x].find(BL.sync_re(boss, "a copy"), pos=pos[x]) else None) for x in ("A", "B")}
    pair.notes.append("%s roles: %s" % (boss, got))
    return next((x for x, r in got.items() if r == "ours"), None)


@pytest.mark.needs_env(RC5)        # (rc5 only: rows 347/349 are not in rc4 48acee027)
@tour(900)
def test_35_boss_copy_hit_flash(pair):
    """Gohma: the boss copy on the non-owner's game, then the owner's and the copy's hit (red flash) on both games"""
    with pair.setup():
        shut_menus(pair)
        need_here(pair)
    pos = {x: pair.log[x].mark() for x in ("A", "B")}
    try:
        warp_in(pair, GOHMA_STAGE)
        fight_ready(pair, GOHMA_STAGE)
        pair.step_both(60)
        owner = owner_of(pair, GOHMA, pos) or "A"                  # (no line: A, noted; its role line is in the notes)
        copy = "B" if owner == "A" else "A"
        snap(pair, 35, "boss-copy-gohma")
        n = 36
        for who in (owner, copy):
            pair.act(who, "hit %s 1" % GOHMA)
            done_f = 0
            for f in FLASH_AT:
                pair.step_both(f - done_f)
                done_f = f
                snap(pair, n, "boss-hit-by-%s-%df" % (ROLE[who], f))
                n += 1
            pair.step_both(90)
        for x in ("A", "B"):
            ln = pair.log[x].find(r"coop: test hit %s" % GOHMA, pos=pos[x])
            pair.notes.append("%s: %s" % (x, ln or "no 'coop: test hit %s' line" % GOHMA))
    finally:
        try:
            pair.warp_both(SCENE_CHILD, entrance=WELL_SIDE)
        except Exception as e:                                        # (the lane's recovery warps back anyway)
            pair.notes.append("warp back: %s" % e)
    done(pair)
