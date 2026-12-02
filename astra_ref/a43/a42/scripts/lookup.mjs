/** Convert compact row arrays into indexed dashboard queries. Rates are percentages. */
export function createMonitor(payload) {
  function unpack(table) {
    return table.rows.map(row => Object.fromEntries(
      table.columns.map((name, i) => [name, row[i]])
    ));
  }
  const rows = unpack(payload.pairs);
  const pairs = new Map(rows.map(row => [
    JSON.stringify([row.a, row.b, row.months]), row
  ]));
  const flatLimit = payload.settings.near_flat_abs_z;
  function state(z) {
    if (Math.abs(z) <= flatLimit) return "flat";
    return z < 0 ? "down" : "up";
  }
  return {
    asOf: payload.as_of,
    pair(a, b, months) {
      return pairs.get(JSON.stringify([a, b, months])) ?? null;
    },
    matchingPairs(months, aState, bState) {
      const allowed = new Set(["down", "flat", "up"]);
      if (!allowed.has(aState) || !allowed.has(bState)) {
        throw new RangeError("Use down, flat, or up for each leg.");
      }
      // Equivalent orientations are retained because the first leg is the anchor.
      return rows.filter(row => row.status === "current" && row.months === months &&
          state(row.z_a) === aState && state(row.z_b) === bState)
        .sort((left, right) => right.rarity_pct - left.rarity_pct);
    },
    bestPartners: unpack(payload.tables.best_partners),
    unusualNow: unpack(payload.tables.unusual_now)
  };
}
