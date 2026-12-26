#!/usr/bin/env node
import { readFileSync, realpathSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { Command } from "commander";
import { parse } from "csv-parse/sync";

export function readOrders(text) {
  return parse(text, { columns: true, skip_empty_lines: true, trim: true })
    .map((row) => ({ ...row, bags: Number(row.bags) }));
}

/** The bags of each seed, for one garden or for all of them. */
export function totals(orders, garden) {
  const perGarden = {};
  for (const order of orders) {
    if (garden && order.garden !== garden) continue;
    perGarden[order.garden] ??= {};
    perGarden[order.garden][order.seed] = order.bags;
  }
  const sum = {};
  for (const seeds of Object.values(perGarden)) {
    for (const [seed, bags] of Object.entries(seeds)) sum[seed] = (sum[seed] ?? 0) + bags;
  }
  return sum;
}

if (process.argv[1] && realpathSync(process.argv[1]) === fileURLToPath(import.meta.url)) {
  const program = new Command("seed-totals")
    .description("Add up the seeds our gardens order")
    .argument("<file>", "the orders, as CSV")
    .option("--garden <name>", "count one garden only")
    .parse();
  const sum = totals(readOrders(readFileSync(program.args[0], "utf8")), program.opts().garden);
  for (const seed of Object.keys(sum).sort()) console.log(`${String(sum[seed]).padStart(4)}  ${seed}`);
}
