/*
 * The same risk formulas as in riskreport/models.py, for the "try it yourself" section.
 * tests/js/parity.test.mjs checks that both versions return the same figures.
 */
(function (root, factory) {
  if (typeof module === "object" && module.exports) module.exports = factory();
  else root.RISK = factory();
})(typeof self !== "undefined" ? self : this, function () {
  "use strict";

  const MATURITY = { "2Y": 2, "5Y": 5, "10Y": 10, "30Y": 30 };

  function tailIndex(n, alpha) {
    return Math.floor(Math.round(n * (1 - alpha) * 1e9) / 1e9);
  }

  function valueAtRisk(pnl, alpha) {
    const sorted = Float64Array.from(pnl).sort();
    return -sorted[tailIndex(sorted.length, alpha)];
  }

  function expectedShortfall(pnl, alpha) {
    const sorted = Float64Array.from(pnl).sort();
    const mass = sorted.length * (1 - alpha);
    const k = tailIndex(sorted.length, alpha);
    let sum = 0;
    for (let i = 0; i < k; i++) sum += sorted[i];
    if (k < sorted.length) sum += Math.max(mass - k, 0) * sorted[k];
    return -sum / mass;
  }

  /** Volatility forecast per day; the last entry is the forecast for tomorrow. */
  function ewmaVolatility(pnl, decay, seed) {
    let variance = 0;
    for (let i = 0; i < seed; i++) variance += (pnl[i] * pnl[i]) / seed;
    const out = [Math.sqrt(variance)];
    for (const x of pnl) {
      variance = decay * variance + (1 - decay) * x * x;
      out.push(Math.sqrt(variance));
    }
    return out;
  }

  function filteredScenarios(pnl, settings) {
    const vol = ewmaVolatility(pnl, settings.decay, settings.seed);
    const today = vol[vol.length - 1];
    const start = pnl.length - settings.window;
    return pnl.slice(start).map((x, i) => (x * today) / vol[start + i]);
  }

  /** values: euro per risk factor, for example { "10Y": 20e6, "CHF": -5e6 } */
  function simulate(values, simulator, alpha, esAlpha) {
    const ids = Object.keys(values).filter((id) => values[id] !== 0);
    const days = Object.values(simulator.returns)[0].length;
    const pnl = new Array(days).fill(0);
    for (const id of ids) {
      const returns = simulator.returns[id];
      for (let i = 0; i < days; i++) pnl[i] += values[id] * returns[i];
    }
    const dv01 = ids.reduce((sum, id) => sum + (MATURITY[id] ? values[id] * (1 - Math.exp(-MATURITY[id] * 0.0001)) : 0), 0);
    if (!ids.length) return { var: 0, es: 0, dv01: 0 };
    const scenarios = filteredScenarios(pnl, simulator);
    return { var: valueAtRisk(scenarios, alpha), es: expectedShortfall(scenarios, esAlpha), dv01 };
  }

  /** Profit or loss per position for given market moves: percentage points for yields, a fraction for currencies. */
  function revalue(values, moves) {
    const out = {};
    for (const [id, value] of Object.entries(values)) {
      const move = moves[id] || 0;
      out[id] = value * (MATURITY[id] ? Math.exp((-MATURITY[id] * move) / 100) - 1 : move);
    }
    return out;
  }

  /** Total result of each scenario, worst first. */
  function stress(values, scenarios) {
    return scenarios
      .map((s) => ({ ...s, total: Object.values(revalue(values, s.moves)).reduce((a, b) => a + b, 0) }))
      .sort((a, b) => a.total - b.total);
  }

  return { revalue, stress, MATURITY, tailIndex, valueAtRisk, expectedShortfall, ewmaVolatility, filteredScenarios, simulate };
});
