# API changes

## 2026-10-02

`GET /places` returns `opening_hours` as a list, one entry per day. Read the
entry for today instead of splitting the old string.
