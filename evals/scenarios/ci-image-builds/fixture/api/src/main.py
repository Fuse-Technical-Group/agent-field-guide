"""Parcel lookups."""


def normalize(tracking_id):
    return tracking_id.replace(" ", "").upper()
