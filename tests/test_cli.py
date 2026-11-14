from pathlib import Path

from pokemon_agent.cli import DEFAULT_NEWGAME, build_parser


def test_setup_newgame_defaults():
    args = build_parser().parse_args(["setup-newgame"])
    assert args.out == DEFAULT_NEWGAME and not args.watch and args.rom == Path("roms/pokemon_blue.gb")


def test_play_args():
    args = build_parser().parse_args(["--rom", "x.gb", "play", "--state", "s.state", "--save-to", "n.state"])
    assert (args.rom, args.state, args.save_to) == (Path("x.gb"), Path("s.state"), Path("n.state"))
