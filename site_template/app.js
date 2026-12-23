/* Renders the report from data.js. No framework, no external requests. */
(function () {
  "use strict";
  const R = window.REPORT, en = I18N.lang === "en";
  const $ = (id) => document.getElementById(id);
  const name = (item) => (en ? item.en : item.de);

  /* ---------- Formatting ---------- */
  const number = (v, digits = 0) => new Intl.NumberFormat(I18N.locale, { minimumFractionDigits: digits, maximumFractionDigits: digits }).format(v).replace("-", "−");
  const euro = (v) => (en ? `${v < 0 ? "−" : ""}€${number(Math.abs(v))}` : `${number(v)} €`);
  const million = (v, digits = 1) => (en ? `${v < 0 ? "−" : ""}€${number(Math.abs(v) / 1e6, digits)}m` : `${number(v / 1e6, digits)} Mio. €`);
  const signed = (v, format) => (v > 0 ? "+" : "") + format(v);
  const percent = (v, digits = 0) => `${number(v * 100, digits)}${en ? "%" : " %"}`;
  const date = (iso) => {
    const [y, m, d] = iso.split("-").map(Number);
    return en ? new Date(Date.UTC(y, m - 1, d)).toLocaleDateString("en-GB", { day: "numeric", month: "short", year: "numeric", timeZone: "UTC" }) : `${String(d).padStart(2, "0")}.${String(m).padStart(2, "0")}.${y}`;
  };

  /* ---------- DOM helpers: text always goes in as text, never as HTML ---------- */
  function h(tag, attrs, ...children) {
    const node = document.createElement(tag);
    for (const [k, v] of Object.entries(attrs || {})) {
      if (k === "style") node.style.cssText = v;
      else if (k.startsWith("on")) node.addEventListener(k.slice(2), v);
      else if (v !== false && v != null) node.setAttribute(k, v === true ? "" : v);
    }
    node.append(...children.flat().filter((c) => c != null));
    return node;
  }
  function s(tag, attrs, text) {
    const node = document.createElementNS("http://www.w3.org/2000/svg", tag);
    for (const [k, v] of Object.entries(attrs)) node.setAttribute(k, v);
    if (text != null) node.textContent = text;
    return node;
  }
  function table(target, head, rows, numeric = []) {
    const cell = (tag, c, i) => h(tag, { class: numeric.includes(i) ? "num" : null, "data-label": tag === "td" ? head[i] : null }, c);
    target.replaceChildren(
      h("thead", {}, h("tr", {}, head.map((c, i) => cell("th", c, i)))),
      h("tbody", {}, rows.map((row) => h("tr", { class: row.class || null }, (row.cells || row).map((c, i) => cell("td", c, i))))));
  }
  const ICON = { green: "✓", ok: "✓", amber: "!", warn: "!", yellow: "!", red: "✕", fail: "✕" };
  const STATUS = {
    green: t("grün", "green"), amber: t("gelb", "amber"), red: t("rot", "red"), yellow: t("gelb", "yellow"),
    ok: "OK", warn: t("prüfen", "check"), fail: t("Fehler", "error"),
  };
  const badge = (state, text) => h("span", { class: `st ${state}` }, h("span", { "aria-hidden": "true" }, ICON[state]), text || STATUS[state]);

  /* ---------- Tooltip ---------- */
  const tip = $("tip");
  function showTip(x, y, title, rows) {
    tip.replaceChildren(h("b", {}, title), ...rows.map(([label, value, color]) =>
      h("div", { class: "r" }, h("em", {}, color ? h("i", { style: `background:${color}` }) : null, label), h("strong", {}, value))));
    tip.style.display = "block";
    const box = tip.getBoundingClientRect();
    tip.style.left = `${Math.max(8, Math.min(x + 14, innerWidth - box.width - 8))}px`;
    tip.style.top = `${y - box.height - 14 < 8 ? y + 18 : y - box.height - 14}px`;
  }
  const hideTip = () => { tip.style.display = "none"; };
  addEventListener("scroll", hideTip, { passive: true });

  /* ---------- Head, tiles, summary ---------- */
  const H = R.headline;
  const amber = R.limits.filter((l) => l.status === "amber").length, red = R.limits.filter((l) => l.status === "red").length;
  const good = R.checks.filter((c) => c.status === "ok").length;
  $("chips").append(
    h("span", { class: "chip" }, t("Marktdaten vom ", "Market data of ") + date(R.asof)),
    h("span", { class: "chip" }, t(`Datenprüfung: ${good} von ${R.checks.length} ohne Befund`, `Data checks: ${good} of ${R.checks.length} clear`)),
    h("span", { class: "chip" }, t(`Limits: ${red} rot, ${amber} gelb, ${R.limits.length - red - amber} grün`, `Limits: ${red} red, ${amber} amber, ${R.limits.length - red - amber} green`)));
  const age = Math.floor((Date.now() - Date.parse(R.asof)) / 864e5);
  if (age > 8) {
    $("stale").hidden = false;
    $("stale").textContent = t(`Achtung: Die Marktdaten sind ${age} Tage alt. Die tägliche Aktualisierung läuft gerade nicht.`,
      `Please note: the market data are ${age} days old. The daily update is not running at the moment.`);
  }
  const tile = (label, value, note) => h("div", { class: "tile" }, h("div", { class: "label" }, label), h("div", { class: "value" }, value), h("div", { class: "note" }, note));
  $("tiles").append(
    tile(t("Value at Risk, 99 %, 1 Tag", "Value at Risk, 99%, 1 day"), euro(Math.round(H.var)),
      t(`${percent(H.var / H.nav, 2)} des Portfolios. Größere Verluste nur an etwa 1 von 100 Tagen.`, `${percent(H.var / H.nav, 2)} of the portfolio. Larger losses on about 1 day in 100 only.`)),
    tile(t("Expected Shortfall, 97,5 %", "Expected Shortfall, 97.5%"), euro(Math.round(H.es)),
      t("Durchschnittlicher Verlust an den schlimmsten 2,5 % der Tage.", "Average loss on the worst 2.5% of days.")),
    tile(t("Zinsrisiko (DV01)", "Interest rate risk (DV01)"), euro(Math.round(H.dv01)),
      t("Verlust, wenn alle Zinsen um 0,01 Prozentpunkte steigen.", "Loss if all yields rise by 0.01 percentage points.")),
    tile(t("Schlimmstes Stressszenario", "Worst stress scenario"), million(H.stress_worst), name({ de: H.stress_worst_de, en: H.stress_worst_en })));
  $("commentary").append(...R.commentary[I18N.lang].map((line) => h("li", {}, line)));

  /* ---------- Limits ---------- */
  const fmtLimit = (v) => (v >= 5e6 ? million(v) : euro(Math.round(v)));
  table($("limits"), [t("Kennzahl", "Metric"), t("Wert", "Value"), "Limit", t("Ausnutzung", "Use"), "", "Status"],
    R.limits.map((l) => [name(l), fmtLimit(l.value), fmtLimit(l.limit),
      h("div", { class: `meter ${l.status}` }, h("i", { style: `width:${Math.min(100, l.usage * 100).toFixed(1)}%` })),
      percent(l.usage), badge(l.status)]), [1, 2, 4]);

  /* ---------- Risk shares ---------- */
  const shares = R.risk.map((r) => ({ ...r, v: r.value / H.nav, r: r.es / H.es }));
  const widest = Math.max(...shares.flatMap((x) => [x.v, x.r]));
  $("shares").append(...shares.map((x) => h("div", { class: "share" }, h("span", {}, name(x)),
    h("span", { class: "bars", "aria-hidden": "true" },
      h("i", { style: `width:${Math.max(0, x.v / widest * 100)}%;background:var(--quiet)` }),
      h("i", { style: `width:${Math.max(0, x.r / widest * 100)}%;background:var(--brand)` })),
    h("span", { class: "nums" }, percent(x.v), " → ", h("b", {}, percent(x.r))))));

  $("diversification").textContent = t(`Jede Position für sich gerechnet ergäbe zusammen einen VaR von ${euro(Math.round(H.sum_of_single_vars))}. Die Mischung senkt ihn um ${percent(1 - H.var / H.sum_of_single_vars)}.`,
    `Calculated one by one, the positions would add up to a VaR of ${euro(Math.round(H.sum_of_single_vars))}. Mixing them lowers it by ${percent(1 - H.var / H.sum_of_single_vars)}.`);

  /* ---------- Stress tests ---------- */
  const windows = R.worst_windows.map((w) => ({ ...w, kind: "found",
    de: w.horizon === 1 ? "Schlimmster Tag" : `Schlimmste ${w.horizon} Handelstage`, en: w.horizon === 1 ? "Worst day" : `Worst ${w.horizon} business days` }));
  const all = [...R.stress, ...windows];
  const low = Math.min(0, ...all.map((x) => x.total)), high = Math.max(0, ...all.map((x) => x.total)), span = high - low;
  const label = Object.fromEntries(R.risk.map((r) => [r.id, name(r)]));
  function stressRow(x) {
    const left = (Math.min(0, x.total) - low) / span * 100, width = Math.abs(x.total) / span * 100;
    const parts = Object.entries(x.by_position).filter(([, v]) => Math.round(v) !== 0).sort((a, b) => Math.abs(b[1]) - Math.abs(a[1])).slice(0, 5)
      .map(([k, v]) => [label[k], signed(v, (z) => million(z, 2))]);
    const row = h("div", { class: "srow", tabindex: "0" },
      h("span", {}, name(x), x.start ? h("small", {}, `${date(x.start)} – ${date(x.end)}`) : null),
      h("span", { class: "val" }, signed(x.total, (z) => million(z))),
      h("span", { class: "bar", style: `--zero:${-low / span * 100}%`, "aria-hidden": "true" }, h("i", { class: x.total < 0 ? "loss" : "gain", style: `left:${left}%;width:${width}%` })));
    const show = (px, py) => showTip(px, py, t("Beitrag der Positionen", "Contribution of the positions"), parts);
    row.addEventListener("pointermove", (e) => show(e.clientX, e.clientY));
    row.addEventListener("pointerleave", hideTip);
    row.addEventListener("focus", () => { const b = row.getBoundingClientRect(); if (row.matches(":focus-visible")) show(b.left + b.width / 2, b.top); });
    row.addEventListener("blur", hideTip);
    return row;
  }
  for (const [kind, title] of [["historical", t("Frühere Krisen", "Past crises")], ["defined", t("Festgelegte Schocks", "Defined shocks")],
    ["found", t("Schlimmste Zeiträume seit 2004 (ohne Limit)", "Worst periods since 2004 (no limit)")]]) {
    $("stress").append(h("div", {}, h("div", { class: "sgroup" }, title), all.filter((x) => x.kind === kind).map(stressRow)));
  }
  const rs = R.reverse_stress;
  $("reverse").textContent = rs.basis_points == null
    ? t("Umgekehrter Test: Ein Zinsanstieg allein führt hier nicht zu diesem Verlust.", "Reverse test: a rise in yields alone does not cause this loss.")
    : t(`Umgekehrt gefragt: Alle Zinsen müssten um ${number(rs.basis_points / 100, 2)} Prozentpunkte steigen, damit das Portfolio ${percent(rs.loss_share)} verliert.`,
      `Asked the other way round: all yields would have to rise by ${number(rs.basis_points / 100, 2)} percentage points for the portfolio to lose ${percent(rs.loss_share)}.`);

  /* ---------- Backtest chart ---------- */
  const B = R.backtest, state = { days: 250, model: R.model };
  const RANGES = [[250, t("1 Jahr", "1 year")], [1250, t("5 Jahre", "5 years")], [B.pnl.length, t("seit 2006", "since 2006")]];
  const SHORT = { historical: t("Historisch", "Historical"), ewma: "EWMA", filtered: t("Gefiltert", "Filtered") };
  function segment(target, options, key) {
    const buttons = options.map(([value, text]) => h("button", { type: "button", "aria-pressed": String(state[key] === value), onclick: () => {
      state[key] = value;
      buttons.forEach((b, i) => b.setAttribute("aria-pressed", String(options[i][0] === value)));
      drawBacktest();
    } }, text));
    target.append(...buttons);
  }
  segment($("range"), RANGES, "days");
  segment($("model"), B.models.map((m) => [m.id, SHORT[m.id]]), "model");

  function niceStep(range, count) {
    const raw = range / count, power = 10 ** Math.floor(Math.log10(raw));
    return [1, 2, 2.5, 5, 10].map((x) => x * power).find((x) => x >= raw);
  }
  let cursor = null;
  function drawBacktest() {
    const box = $("backtest"), W = box.clientWidth, HT = 320, m = { l: 74, r: 14, t: 10, b: 28 };
    const from = B.pnl.length - state.days, days = B.dates.slice(from), pnl = B.pnl.slice(from), v = B.var[state.model].slice(from);
    const hits = B.models.find((x) => x.id === state.model).hits.filter((i) => i >= from).map((i) => i - from);
    const min = Math.min(...pnl, ...v.map((x) => -x)), max = Math.max(...pnl), step = niceStep(max - min, 5);
    const y0 = Math.floor(min / step) * step, y1 = Math.ceil(max / step) * step;
    const x = (i) => m.l + (i + 0.5) / pnl.length * (W - m.l - m.r), y = (z) => m.t + (y1 - z) / (y1 - y0) * (HT - m.t - m.b);
    const svg = s("svg", { viewBox: `0 0 ${W} ${HT}`, height: HT, "aria-hidden": "true" });
    for (let z = y0; z <= y1 + step / 2; z += step) {
      const zero = Math.abs(z) < step / 2;
      svg.append(s("line", { x1: m.l, x2: W - m.r, y1: y(z), y2: y(z), class: zero ? "axis" : "grid" }),
        s("text", { x: m.l - 10, y: y(z) + 4, "text-anchor": "end" }, zero ? "0" : million(z, step < 1e5 ? 2 : 1)));
    }
    const long = state.days > 400, room = W < 560 ? 90 : 70;
    let lastLabel = -Infinity;
    days.forEach((d, i) => {
      const previous = days[i - 1] || "";
      const change = long ? d.slice(0, 4) !== previous.slice(0, 4) : d.slice(0, 7) !== previous.slice(0, 7);
      if (!change || i === 0 || x(i) - lastLabel < room || x(i) > W - m.r - 24) return;
      lastLabel = x(i);
      const text = long ? d.slice(0, 4) : new Date(`${d}T00:00:00Z`).toLocaleDateString(I18N.locale, { month: "short", year: "2-digit", timeZone: "UTC" });
      svg.append(s("line", { x1: x(i), x2: x(i), y1: HT - m.b, y2: HT - m.b + 5, class: "axis" }), s("text", { x: x(i), y: HT - 7, "text-anchor": "middle" }, text));
    });
    const width = Math.max(0.7, Math.min(3, (W - m.l - m.r) / pnl.length * 0.6));
    svg.append(
      s("path", { d: pnl.map((z, i) => `M${x(i).toFixed(1)} ${y(0).toFixed(1)}V${y(z).toFixed(1)}`).join(""), stroke: "var(--q4)", "stroke-width": width, fill: "none" }),
      s("path", { d: v.map((z, i) => `${i ? "L" : "M"}${x(i).toFixed(1)} ${y(-z).toFixed(1)}`).join(""), stroke: "var(--series-2)", "stroke-width": state.days > 2000 ? 1.5 : 2, fill: "none", "stroke-linejoin": "round" }),
      ...hits.map((i) => s("circle", { cx: x(i), cy: y(pnl[i]), r: state.days > 2000 ? 3.5 : 4.5, fill: "var(--loss)", stroke: "var(--surface)", "stroke-width": state.days > 2000 ? 1 : 2 })));
    const hair = s("line", { y1: m.t, y2: HT - m.b, class: "axis", visibility: "hidden" });
    svg.append(hair);
    box.replaceChildren(svg);

    const hitSet = new Set(hits);
    const show = (i, px, py) => {
      cursor = i;
      hair.setAttribute("x1", x(i)); hair.setAttribute("x2", x(i)); hair.setAttribute("visibility", "visible");
      const rows = [[t("Ergebnis", "Result"), signed(pnl[i], euro), "var(--q4)"], [t("VaR-Prognose", "VaR forecast"), euro(-v[i]), "var(--series-2)"]];
      if (hitSet.has(i)) rows.push([t("Verlust größer als Prognose", "Loss larger than forecast"), `${number(-pnl[i] / v[i], 2)} × VaR`, "var(--loss)"]);
      showTip(px, py, date(days[i]), rows);
    };
    const hide = () => { hair.setAttribute("visibility", "hidden"); hideTip(); };
    box.onpointermove = (e) => {
      const b = box.getBoundingClientRect(), i = Math.floor((e.clientX - b.left - m.l) / (W - m.l - m.r) * pnl.length);
      if (i >= 0 && i < pnl.length) show(i, e.clientX, e.clientY); else hide();
    };
    box.onpointerleave = hide;
    box.onblur = hide;
    box.onkeydown = (e) => {
      const move = { ArrowLeft: -1, ArrowRight: 1, PageUp: -20, PageDown: 20 }[e.key];
      if (!move) return;
      e.preventDefault();
      const i = Math.max(0, Math.min(pnl.length - 1, (cursor == null || cursor >= pnl.length ? pnl.length - 1 : cursor) + move)), b = box.getBoundingClientRect();
      show(i, b.left + x(i), b.top + y(pnl[i]));
    };
    const expected = number(pnl.length * (1 - R.alpha), pnl.length < 1000 ? 1 : 0);
    const range = RANGES.find(([value]) => value === state.days)[1], model = name(B.models.find((x2) => x2.id === state.model));
    $("backtest-note").textContent = t(`${model}, ${range}: ${hits.length} Überschreitungen an ${number(pnl.length)} Tagen, erwartet rund ${expected}.`,
      `${model}, ${range}: ${hits.length} exceptions on ${number(pnl.length)} days, about ${expected} expected.`);
    box.setAttribute("aria-label", $("backtest-note").textContent);
    const list = h("table", {});
    table(list, [t("Tag", "Day"), t("Verlust", "Loss"), "VaR", t("Verlust ÷ VaR", "Loss ÷ VaR")],
      hits.slice().reverse().map((i) => [date(days[i]), euro(-pnl[i]), euro(v[i]), number(-pnl[i] / v[i], 2)]), [1, 2, 3]);
    $("hits").replaceChildren(list);
  }
  drawBacktest();
  let frame;
  addEventListener("resize", () => { cancelAnimationFrame(frame); frame = requestAnimationFrame(drawBacktest); });

  const pValue = (p) => (p < 0.001 ? (en ? "<0.001" : "<0,001") : number(p, 3));
  table($("models"), [t("Modell", "Model"), t("Überschreitungen", "Exceptions"), t("Erwartet", "Expected"), "Kupiec p", "Christoffersen p", t("Verlust ÷ VaR an diesen Tagen", "Loss ÷ VaR on these days"), t("Basler Ampel, 250 Tage", "Basel traffic light, 250 days"), t("Ergebnis", "Result")],
    B.models.map((x) => ({ class: x.id === R.model ? "chosen" : null, cells: [name(x) + (x.id === R.model ? t(" (im Bericht verwendet)", " (used in this report)") : ""), number(x.exceptions), number(x.expected),
      pValue(x.p_coverage), pValue(x.p_independence), number(x.excess, 2), badge(x.zone, `${x.last_250} · ${STATUS[x.zone]}`), badge(x.passed ? "green" : "red", x.passed ? t("bestanden", "passed") : t("durchgefallen", "failed"))] })), [1, 2, 3, 4, 5]);
  const SF = B.shortfall;
  $("shortfall").textContent = t(`Auch der Expected Shortfall wird geprüft: An den ${number(SF.days)} Tagen mit einem Verlust über dem VaR 97,5 % war der Verlust im Schnitt ${number(SF.ratio, 2)}-mal so hoch wie vorhergesagt (Test nach McNeil und Frey, p = ${pValue(SF.p_value)}).`,
    `Expected Shortfall is tested as well: on the ${number(SF.days)} days with a loss above the 97.5% VaR, the average loss was ${number(SF.ratio, 2)} times the forecast (McNeil and Frey test, p = ${pValue(SF.p_value)}).`);
  const SC = B.since_choice;
  $("since").textContent = t(`Das Modell wurde am ${date(SC.date)} mit denselben Daten ausgewählt, an denen es hier getestet wird. Eine echte Bewährungsprobe sind nur die Tage danach: bisher ${number(SC.days)} ${SC.days === 1 ? "Tag" : "Tage"} mit ${number(SC.exceptions)} ${SC.exceptions === 1 ? "Überschreitung" : "Überschreitungen"}.`,
    `The model was chosen on ${date(SC.date)} using the same data it is tested on here. Only the days after that are a genuine test: so far ${number(SC.days)} ${SC.days === 1 ? "day" : "days"} with ${number(SC.exceptions)} ${SC.exceptions === 1 ? "exception" : "exceptions"}.`);
  const used = B.models.find((x) => x.id === R.model);
  $("weak").append(t(`Bisher ${used.exceptions} Überschreitungen statt ${number(used.expected)}.`, `So far ${used.exceptions} exceptions instead of ${number(used.expected)}.`));

  /* ---------- Simulator ---------- */
  const base = Object.fromEntries(R.risk.map((r) => [r.id, r.value]));
  let values = { ...base };
  const sliders = {};
  const varLimit = R.limits.find((l) => l.metric === "var").limit;
  $("sliders").append(...R.risk.map((r) => {
    const input = h("input", { type: "range", class: "bar", min: -30, max: 60, step: 1, value: r.value / 1e6, "aria-label": name(r) }), out = h("output", {});
    input.addEventListener("input", () => { values[r.id] = input.value * 1e6; simulate(); });
    sliders[r.id] = { input, out };
    return h("label", { class: "slider" }, h("span", {}, name(r)), input, out);
  }));
  const PRESETS = [
    [t("Musterportfolio", "Sample portfolio"), base],
    [t("Nur kurze Anleihen", "Short bonds only"), { ...base, "2Y": 50e6, "5Y": 25e6, "10Y": 0, "30Y": 0 }],
    [t("Ohne Fremdwährungen", "No foreign currencies"), { ...base, "2Y": 50e6, USD: 0, CHF: 0, GBP: 0, JPY: 0 }],
    [t("Mit Frankenkredit über 20 Mio. €", "With a franc loan of €20 million"), { ...base, CHF: -20e6 }],
  ];
  $("presets").append(...PRESETS.map(([text, set]) => h("button", { type: "button", class: "btn small", onclick: () => { values = { ...set }; simulate(); } }, text)));
  function simulate() {
    for (const [id, { input, out }] of Object.entries(sliders)) {
      input.value = values[id] / 1e6;
      input.style.cssText = `--z:${30 / 90};--v:${(input.value - -30) / 90}`;
      out.textContent = million(values[id], 0);
    }
    const x = RISK.simulate(values, R.simulator, R.alpha, R.es_alpha), use = x.var / varLimit;
    const worst = RISK.stress(values, R.stress)[0];
    const zone = use > 1 ? "red" : use >= 0.8 ? "amber" : "green", change = x.var - H.var;
    $("simout").replaceChildren(
      h("div", { class: "muted" }, t("Value at Risk, 99 %, 1 Tag", "Value at Risk, 99%, 1 day")), h("div", { class: "big" }, euro(Math.round(x.var))),
      h("div", { class: "hint" }, Math.abs(change) < 500 ? t("wie im Musterportfolio", "same as the sample portfolio") : signed(Math.round(change), euro) + t(" gegenüber dem Musterportfolio", " compared with the sample portfolio")),
      h("div", { class: "row", style: "margin-top:12px" }, h("div", { class: `meter ${zone}`, style: "flex:1" }, h("i", { style: `width:${Math.min(100, use * 100)}%` })), badge(zone, `${percent(use)} ${t("vom Limit", "of the limit")}`)),
      h("dl", {}, h("dt", {}, "Expected Shortfall, " + (en ? "97.5%" : "97,5 %")), h("dd", {}, euro(Math.round(x.es))),
        h("dt", {}, t("Zinsrisiko (DV01)", "Interest rate risk (DV01)")), h("dd", {}, euro(Math.round(x.dv01))),
        h("dt", {}, t("Schlimmstes Szenario: ", "Worst scenario: ") + name(worst)), h("dd", {}, signed(worst.total, (z) => million(z))),
        h("dt", {}, t("Portfoliowert", "Portfolio value")), h("dd", {}, million(Object.values(values).reduce((a, b) => a + b, 0), 0))));
    explainFrancLoan(x.var);
  }
  /* A franc loan can lower the VaR and still be dangerous. The page has to say so. */
  function explainFrancLoan(current) {
    const box = $("insight"), shock = R.stress.find((x) => x.id === "snb");
    box.hidden = !(values.CHF < 0 && shock);
    if (box.hidden) return;
    const effect = current - RISK.simulate({ ...values, CHF: 0 }, R.simulator, R.alpha, R.es_alpha).var;
    const cost = million(Math.abs(RISK.revalue({ CHF: values.CHF }, shock.moves).CHF)), size = euro(Math.abs(Math.round(effect)));
    box.textContent = effect < 0
      ? t(`Der Frankenkredit senkt den VaR um ${size}. Der Franken ist zuletzt oft dann gestiegen, wenn auch Anleihen gewonnen haben, und das gleicht sich im Alltag teilweise aus. Beim Frankenschock im Jänner 2015 hätte derselbe Kredit aber innerhalb von zwei Tagen ${cost} gekostet. Darum braucht es neben dem VaR immer auch Stresstests.`,
        `The franc loan lowers the VaR by ${size}. The franc has recently tended to rise when bonds gained as well, so on ordinary days the two partly offset each other. In the franc shock of January 2015, however, the same loan would have cost ${cost} within two days. That is why VaR always needs stress tests beside it.`)
      : t(`Der Frankenkredit erhöht den VaR um ${size}. Beim Frankenschock im Jänner 2015 hätte derselbe Kredit innerhalb von zwei Tagen ${cost} gekostet.`,
        `The franc loan raises the VaR by ${size}. In the franc shock of January 2015 the same loan would have cost ${cost} within two days.`);
  }
  simulate();

  /* ---------- Data checks ---------- */
  $("checks").append(...R.checks.map((c) => h("li", {}, badge(c.status), h("span", {}, name(c)))));
  const jumps = h("table", {});
  table(jumps, [t("Tag", "Day"), t("Reihe", "Series"), t("Bewegung", "Move"), t("Vielfaches der üblichen Schwankung", "Multiple of normal volatility")],
    R.jumps.slice().sort((a, b) => b.sigmas - a.sigmas).map((j) => [date(j.date), label[j.factor],
      j.factor.endsWith("Y") && j.factor !== "JPY" ? `${signed(j.move, (z) => number(z, 2))} ${t("Prozentpunkte", "percentage points")}` : `${signed(j.move, (z) => number(z, 1))}${en ? "%" : " %"} ${t("Euro-Kurs", "euro rate")}`,
      `${number(j.sigmas, 0)} ×`]), [2, 3]);
  $("jumps").replaceChildren(jumps);
})();
