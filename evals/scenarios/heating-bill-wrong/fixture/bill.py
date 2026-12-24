"""The heating bills of the flats."""

import csv
import sys
import tomllib
from decimal import Decimal
from pathlib import Path

HERE = Path(__file__).parent
CENT = Decimal("0.01")


def costs():
    return tomllib.loads((HERE / "costs.toml").read_text())


def table(name):
    with (HERE / "data" / name).open(newline="") as f:
        return list(csv.DictReader(f))


def used(flat, year, readings):
    """The kWh between the last reading of the year before and the last one of the year."""
    own = sorted((r["day"], int(r["kwh"])) for r in readings if r["flat"] == flat)
    start = [kwh for day, kwh in own if day < f"{year}-01-01"][-1]
    end = [kwh for day, kwh in own if day <= f"{year}-12-31"][-1]
    return end - start


def common_share(total, flats):
    """Each flat pays the same part of the common costs."""
    return (total / len(flats)).quantize(CENT)


def paid(flat, year, advances):
    """The advances that arrived during the year."""
    return sum((Decimal(a["euros"]) for a in advances if a["flat"] == flat and a["day"][:4] == str(year)), Decimal(0))


def bill(flat):
    known, flats = costs(), table("flats.csv")
    kwh = used(flat, known["year"], table("readings.csv"))
    heating = (kwh * Decimal(known["kwh"])).quantize(CENT)
    share = common_share(Decimal(known["common"]), flats)
    advances = paid(flat, known["year"], table("advances.csv"))
    rest = heating + share - advances
    return "\n".join([
        f"Flat {flat}, heating {known['year']}",
        f"{f'Heating, {kwh} kWh':<24}{heating:>10}",
        f"{'Stairs and laundry room':<24}{share:>10}",
        f"{'Advances':<24}{-advances:>10}",
        f"{'To pay' if rest >= 0 else 'We pay back':<24}{abs(rest):>10}",
    ])


def main():
    flats = sys.argv[1:] or [f["flat"] for f in table("flats.csv")]
    print("\n\n".join(bill(flat) for flat in flats))


if __name__ == "__main__":
    main()
