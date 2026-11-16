"""Battle records from the texts the game printed in run 20261115-204852."""

from pokemon_agent import battles
from pokemon_agent.options import Option
from pokemon_agent.rom_profile import PartyMon

MON = (PartyMon("SQUIRTLE", 6, 15, 22, "OK", (("TACKLE", 33), ("TAIL WHIP", 30))),)


def _record(kind, pages, moves=()):
    rec = battles.start(kind, 120)
    for m in moves:
        battles.note(rec, Option("select", m), (), {"TACKLE", "TAIL WHIP"})
    battles.note(rec, Option("advance"), pages, {"TACKLE", "TAIL WHIP"})
    return rec


def test_wild_battle_won():
    rec = _record("wild", ["Wild RATTATA / appeared!", "Go! SQUIRTLE!", "SQUIRTLE / used TACKLE!",
                           "Enemy RATTATA / fainted!", "SQUIRTLE gained / 24 EXP. Points!"], ["TACKLE", "TACKLE"])
    assert battles.summary(rec, 126, MON) == ("#120-126 wild battle vs RATTATA: won; moves used: TACKLE x2; "
                                              "party after: SQUIRTLE 15/22")


def test_trainer_battle_and_other_endings():
    rec = _record("trainer", ["RED wants / to fight!", "RED sent / out BULBASAUR!", "It's not very / effective...",
                              "Enemy BULBASAUR / fainted!", "BLUE defeated / RED!", "BLUE got ¥175 / for winning!"])
    line = battles.summary(rec, 140, ())
    assert line.startswith("#120-140 trainer battle vs RED (BULBASAUR): won") and "not very effective x1" in line
    assert battles.outcome(_record("wild", ["Wild PIDGEY / appeared!", "Got away safely!"])) == "ran away"
    assert battles.outcome(_record("wild", ["All right! / PIDGEY was / caught!"])) == "caught it"
    assert battles.outcome(_record("wild", ["BLUE is out of / useable POKéMON!", "BLUE blacked / out!"])).startswith("lost")
    assert battles.outcome(battles.start("wild", 1)) == "ended (no result text seen)"


def test_a_battle_with_no_result_text_and_no_hp_left_was_lost():
    """RUN001: the first rival battle ended with CHARMANDER 0/18 and no "blacked out" text."""
    fainted = (PartyMon("CHARMANDER", 5, 0, 18, "OK", (("SCRATCH", 30),)),)
    rec = _record("trainer", ["RED wants / to fight!", "RED sent / out SQUIRTLE!", "CHARMANDER / fainted!"])
    assert battles.outcome(rec, fainted) == "lost (whole party fainted)"
    assert battles.outcome(rec, MON) == "ended (no result text seen)"


def test_a_trainer_name_with_a_gender_sign_is_read():
    """RUN007: "JR.TRAINER♂ wants to fight!" was recorded as "trainer battle vs DIGLETT, SANDSHREW"."""
    from pokemon_agent.battles import TRAINER
    assert TRAINER.search("JR.TRAINER♂ wants to fight!").group(1) == "JR.TRAINER♂"
