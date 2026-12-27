// A disk image holds a line with the format, a line with the number of entries,
// then the entries, one per line, and zeros up to its full size.
exports.entries = (image) => {
  const [format, count, ...lines] = image.toString("utf8", 0, image.indexOf(0)).split("\n");
  if (format !== "LOGSTORE3") throw new Error("not a logstore image");
  return lines.slice(0, Number(count));
};
