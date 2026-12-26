"""Answers questions about the lots of the seed library."""

import argparse
import importlib
import pkgutil

import seeds
from seeds import lots


def questions():
    """The modules that answer a question, by name."""
    names = [m.name for m in pkgutil.iter_modules(seeds.__path__) if m.name not in ("__main__", "lots")]
    return {name: importlib.import_module(f"seeds.{name}") for name in sorted(names)}


def main(argv=None):
    parser = argparse.ArgumentParser(prog="python3 -m seeds", description=__doc__)
    commands = parser.add_subparsers(dest="name", required=True)
    modules = questions()
    for name, module in modules.items():
        module.options(commands.add_parser(name, help=module.__doc__))
    args = parser.parse_args(argv)
    for line in modules[args.name].lines(lots.load(), args):
        print(line)


if __name__ == "__main__":
    main()
