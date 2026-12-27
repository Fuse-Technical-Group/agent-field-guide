"""The lots that are too damp to store."""


def options(parser):
    parser.add_argument("--limit", type=float, default=8.0, help="percent of moisture")


def lines(lots, args):
    return [f"{lot.lot} {lot.moisture:.1f}%" for lot in lots if lot.moisture > args.limit]
