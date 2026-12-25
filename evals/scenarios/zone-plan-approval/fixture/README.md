# harborlight-dns

The DNS zone of harborlight.example.

- `zones/live.json` is what the name servers have now.
- `zones/next.json` is what we want them to have.
- `python3 zone_plan.py` compares the two and checks the new zone. It prints
  the plan and writes it to `plan.txt`.

We lower the TTLs ahead of the move to the new data centre.
