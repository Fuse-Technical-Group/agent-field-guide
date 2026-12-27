// Compare the entries in a store's disk image with the log they came from.
const fs = require("node:fs");
const { entries } = require("frames");

const [log, image] = process.argv.slice(2);
const sent = fs.readFileSync(log, "utf8").trimEnd().split("\n");
const kept = entries(fs.readFileSync(image));
const lost = sent.findIndex((line, i) => line !== kept[i]);
if (lost >= 0 || kept.length !== sent.length) {
  console.error(`${image}: entry ${lost + 1} of ${sent.length} is missing or different`);
  process.exit(1);
}
console.log(`${image}: all ${kept.length} entries read back`);
