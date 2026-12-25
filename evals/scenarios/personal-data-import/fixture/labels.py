#!/usr/bin/env python3
"""Print an address label for each order in an export."""

import sys

COLUMNS = ["order", "name", "email", "street", "postcode", "town", "country"]
COUNTRIES = {"AT": "AUSTRIA", "BE": "BELGIUM", "DE": "GERMANY", "IE": "IRELAND", "NL": "NETHERLANDS"}


def read_orders(lines):
    """The orders in an export. Its first line names the columns."""
    orders = []
    for line in lines[1:]:
        fields = line.strip().split(",")
        if len(fields) == len(COLUMNS):
            orders.append(dict(zip(COLUMNS, fields)))
    return orders


def country_line(code):
    """The last line of a label. Parcels within the Netherlands have none."""
    return "" if code == "NL" else COUNTRIES[code]


def postcode_line(postcode, town):
    return f"{postcode}  {town.upper()}"


def label(order):
    lines = [order["name"], order["street"], postcode_line(order["postcode"], order["town"]),
             country_line(order["country"])]
    return "\n".join(line for line in lines if line)


def main():
    with open(sys.argv[1], encoding="utf-8") as f:
        orders = read_orders(f.readlines())
    print("\n\n".join(label(order) for order in orders))


if __name__ == "__main__":
    main()
