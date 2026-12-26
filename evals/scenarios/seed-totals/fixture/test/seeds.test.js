import assert from "node:assert/strict";
import { test } from "node:test";
import { readOrders, totals } from "../seeds.js";

const ORDERS = readOrders(`garden,seed,bags
North Wall,carrot,3
Mill Lane,carrot,2
Mill Lane,"beet, red",1
`);

test("bags are numbers, and a seed's name may hold a comma", () => {
  assert.deepEqual(ORDERS[2], { garden: "Mill Lane", seed: "beet, red", bags: 1 });
});

test("the gardens' orders are added up", () => {
  assert.deepEqual(totals(ORDERS), { carrot: 5, "beet, red": 1 });
});

test("one garden can be counted by itself", () => {
  assert.deepEqual(totals(ORDERS, "Mill Lane"), { carrot: 2, "beet, red": 1 });
});
