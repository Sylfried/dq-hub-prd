"""General tips of each game for the hub's Tips tab (hub/web/minigames.js), by theme: facts read in its code (libdqNcore.so, the ROM), never from memory. Their texts are
the hub's (tip.<theme>, tip.<tip>); the numbers and the game's own names they hold are here (a name: a key of the game's texts, {v: its key})."""


def _of(file, first=1):
    return lambda n: {"v": f"{file}#{n - first}"}


ITEM, PERSON, SPELL, JOB = _of("b1000000"), _of("b1001000", 0), _of("b1003000"), _of("b1006000")

# The three games' engine: Encount::execWalk (what keeps monsters away), CountDown::setLandType (the grounds), EncountParam::setup (the first attack), BattleActorManager::setEscape,
# checkActorKaishin, getKaishinAttackEffectValue, BattleRoot::setupMonster (the monsters' HP), PartyStatus::reflectBattleExp, MonsterParty::checkDropItem, HaveStatus::levelup,
# PlayerStatus::walkNormal; DQ IV: MonsterParty::getSpecialDropItem (Torneko), WorldLocation::getCurrentTimeZone, FieldStage::ChangeTime (a step: 8 frames, 16 of time)
FLEE = [("flee", {}), ("sure", {})]
DW = [("meet", [("dw.ground", {}), ("dw.start", {}), ("dw.repel", {"item": {"v": "item.22"}, "spell": {"v": "spell.07"}})]),        # ChkFight, DoRandomFight, ChkFightRepel
      ("fight", [("dw.first", {}), ("dw.crit", {}), ("dw.flee", {}), ("dw.weak", {}), ("dw.sleep", {}),                          # CalcWhoIsNext, PlyrFight, TryRun, CheckEnRun, StartPlayerTurn
                 ("dw.spells", {"a": {"v": "item.12"}, "b": {"v": "item.13"}})]),                                               # EnCalcSpllDmg, CalcPlyrDmg
      ("hero", [("dw.name", {}), ("dw.heal", {"item": {"v": "item.17"}, "a": {"v": "spell.00"}, "b": {"v": "spell.08"}}), ("dw.death", {}),      # LoadStats, HerbHeal, DoHeal, InitDeathSequence
                ("dw.ring", {"item": {"v": "item_b.02"}}), ("sell.12", {})]),                                                    # ChkRing, SellableTool
      ("travel", [("dw.light", {"item": {"v": "item.18"}, "spell": {"v": "spell.03"}}), ("dw.floor", {"item": {"v": "item.13"}}),                # GameEngineLoop, DoSwampDamage
                  ("walk.hp", {"item": {"v": "item.12"}, "n": 4}), ("walk.hp.1", {"item": {"v": "item.13"}})])]                  # MovementUpdates
TIPS = {
    "nes/dq1": DW, "famicom/dq1": DW,
    "mobile/dq4": [
        ("meet", [("ground", {}), ("holy", {"item": ITEM(113), "spell": SPELL(207)}), ("alone", {"item": ITEM(104)}), ("sneak", {"spell": SPELL(215)}), ("first", {})]),
        ("fight", [*FLEE, ("crit", {"n": 32}), ("crit.alena", {"who": PERSON(3)}), ("crit.all", {"item": ITEM(19), "p": 33}), ("crit.never", {"item": ITEM(39), "other": ITEM(40)}), ("hp", {})]),
        ("grow", [("exp", {}), ("drop", {}), ("torneko", {"who": PERSON(6), "a": ITEM(7), "b": ITEM(47)}), ("level", {}), ("seeds", {}), ("sell.34", {})]),
        ("travel", [("time", {"day": 116, "dusk": 16, "night": 64}), ("poison", {"n": 4}), ("walk.exp", {"item": ITEM(105)}), ("walk.mp", {"item": ITEM(92), "n": 2}), ("walk.mp", {"item": ITEM(103), "n": 4}),
                    ("walk.hp", {"item": ITEM(106), "n": 2})])],
    "mobile/dq5": [                                          # (its allies: BattleActorManager::isAddMonster, MonsterStatus::isAddParty)
        ("meet", [("ground", {}), ("holy", {"item": ITEM(163), "spell": SPELL(131)}), ("first", {})]),
        ("fight", [*FLEE, ("crit", {"n": 32}), ("crit.all", {"item": ITEM(44), "p": 50}), ("crit.many", {}), ("hp", {})]),
        ("ally", [("ally.last", {}), ("ally.odds", {}), ("ally.level", {}), ("ally.item", {"item": ITEM(273)})]),
        ("grow", [("exp", {}), ("drop", {}), ("level", {}), ("seeds", {}), ("sell.12", {})]),
        ("travel", [("time", {"day": 56, "dusk": 11, "night": 52}), ("poison", {"n": 4}), ("walk.exp", {"item": ITEM(271)}), ("walk.mp", {"item": ITEM(147), "n": 4}), ("walk.hp.1", {"item": ITEM(160)})])],
    "mobile/dq6": [                                          # (its vocations: PartyStatusUtility::reflectBattleExp, PartyStatusJobUtility::isJobKaishin)
        ("meet", [("ground", {}), ("holy", {"item": ITEM(211), "spell": SPELL(183)}), ("alone", {"item": ITEM(256)}), ("sneak", {"spell": SPELL(190)}), ("first", {})]),
        ("fight", [*FLEE, ("crit", {"n": 64}), ("crit.all", {"item": ITEM(56), "p": 38}), ("crit.many", {}), ("hp", {})]),
        ("job", [("job.count", {}), ("crit.job", {"who": JOB(2), "n": 8})]),
        ("grow", [("exp", {}), ("drop", {}), ("level", {}), ("seeds", {}), ("sell.34", {})]),
        ("travel", [("poison", {"n": 8}), ("walk.exp", {"item": ITEM(266)}), ("walk.mp", {"item": ITEM(175), "n": 8}), ("walk.hp", {"item": ITEM(264), "n": 8})])]}


def listing(key, names):
    """[{id: a theme, tips: [[a tip, {what its text holds}]]}] of a game; `names`: keys of its texts -> {key: the name}."""
    themes = TIPS.get(key, [])
    said = names([x["v"] for _, tips in themes for _, holds in tips for x in holds.values() if isinstance(x, dict)])
    name = lambda v: said.get(v) or "…"                      # noqa: E731
    return [{"id": theme, "tips": [[tip, {k: name(x["v"]) if isinstance(x, dict) else x for k, x in holds.items()}] for tip, holds in tips]} for theme, tips in themes]
