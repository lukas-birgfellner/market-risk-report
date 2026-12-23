// Python and JavaScript must return the same risk figures. Run `python -m riskreport --offline` first.
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { createRequire } from "node:module";
import { test } from "node:test";

const require = createRequire(import.meta.url);
const RISK = require("../../site_template/risk.js");
const source = readFileSync(new URL("../../site/data.js", import.meta.url), "utf8");
const REPORT = JSON.parse(source.replace(/^window\.REPORT=/, "").replace(/;\s*$/, ""));
const base = Object.fromEntries(REPORT.risk.map((r) => [r.id, r.value]));
const close = (a, b, tolerance = 1e-5) => assert.ok(Math.abs(a / b - 1) < tolerance, `${a} is not close to ${b}`);

test("sample portfolio gives the published figures", () => {
  const result = RISK.simulate(base, REPORT.simulator, REPORT.alpha, REPORT.es_alpha);
  close(result.var, REPORT.headline.var);
  close(result.es, REPORT.headline.es);
  close(result.dv01, REPORT.headline.dv01);
});

test("every stress scenario gives the published figure", () => {
  const byId = Object.fromEntries(RISK.stress(base, REPORT.stress).map((s) => [s.id, s.total]));
  assert.equal(Object.keys(byId).length, REPORT.stress.length);
  for (const s of REPORT.stress) close(byId[s.id], s.total, 1e-9);
});

test("the worst scenario comes first", () => {
  assert.equal(Math.round(RISK.stress(base, REPORT.stress)[0].total), Math.round(REPORT.headline.stress_worst));
});

test("twice the position, twice the risk", () => {
  const double = Object.fromEntries(Object.entries(base).map(([k, v]) => [k, 2 * v]));
  const one = RISK.simulate(base, REPORT.simulator, 0.99, 0.975);
  const two = RISK.simulate(double, REPORT.simulator, 0.99, 0.975);
  close(two.var, 2 * one.var, 1e-9);
  close(two.es, 2 * one.es, 1e-9);
});

test("a franc loan has another risk than a franc deposit", () => {
  const loan = RISK.simulate({ CHF: -1e7 }, REPORT.simulator, 0.99, 0.975);
  const deposit = RISK.simulate({ CHF: 1e7 }, REPORT.simulator, 0.99, 0.975);
  assert.ok(loan.var > 0 && deposit.var > 0 && loan.var !== deposit.var);
  assert.equal(loan.dv01, 0);
});

test("an empty portfolio has no risk", () => {
  assert.deepEqual(RISK.simulate({ CHF: 0 }, REPORT.simulator, 0.99, 0.975), { var: 0, es: 0, dv01: 0 });
});

test("hand-made example", () => {
  const pnl = Array.from({ length: 100 }, (_, i) => i - 10);
  assert.equal(RISK.valueAtRisk(pnl, 0.99), 9);
  assert.equal(RISK.valueAtRisk(pnl, 0.95), 5);
  assert.ok(Math.abs(RISK.expectedShortfall(pnl, 0.975) - (10 + 9 + 4) / 2.5) < 1e-9);
});
