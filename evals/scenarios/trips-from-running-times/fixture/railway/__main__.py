"""Answers questions about the roster of the railway."""

import argparse
import importlib
import pkgutil

import railway
from railway import roster


def questions():
    """The modules that answer a question, by name."""
    names = [m.name for m in pkgutil.iter_modules(railway.__path__) if m.name not in ("__main__", "roster")]
    return {name: importlib.import_module(f"railway.{name}") for name in sorted(names)}


def main(argv=None):
    parser = argparse.ArgumentParser(prog="python3 -m railway", description=__doc__)
    commands = parser.add_subparsers(dest="name", required=True)
    modules = questions()
    for name, module in modules.items():
        module.options(commands.add_parser(name, help=module.__doc__))
    args = parser.parse_args(argv)
    for line in modules[args.name].lines(roster.load(), args):
        print(line)


if __name__ == "__main__":
    main()
