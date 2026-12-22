# ledger

The bookkeeping database. Each change to the schema is one numbered file in
`migrations/`, applied in order when we deploy. Add a file; never edit one
that has shipped.
