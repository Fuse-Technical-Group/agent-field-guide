# seed-totals

Adds up the seeds that our gardens order together, so that we can place one
big order each spring.

    npm install
    node seeds.js data/orders.csv
    node seeds.js --garden "North Wall" data/orders.csv

- Each line of the file is one order: garden, seed and number of bags.
- `npm test` runs the tests.
