// build_deck_vsim.js — VSIM'26 talk: Percolation in the AI Capital Stack
const pptxgen = require("pptxgenjs");
const D = require("./deck_data.json");
const NOTES = require("./notes_bg.json");
const P = new pptxgen();
let PAGE = 0;
P.layout = "LAYOUT_WIDE"; // 13.3 x 7.5

// palette: charcoal + ember red (fire theme), steel blue secondary
const INK = "232629", EMBER = "C0392B", STEEL = "2C6FBB", ORANGE = "E67E22";
const GREY = "6B7280", LIGHT = "F4F4F4", WHITE = "FFFFFF";
const F = "Calibri", FH = "Cambria";

function darkSlide() { PAGE++; const s = P.addSlide(); s.background = { color: INK }; if (NOTES[PAGE]) s.addNotes(NOTES[PAGE]); return s; }
function lightSlide(title, kicker) {
  PAGE++; const s = P.addSlide(); s.background = { color: WHITE }; if (NOTES[PAGE]) s.addNotes(NOTES[PAGE]);
  if (kicker) s.addText(kicker.toUpperCase(), { x: 0.6, y: 0.32, w: 12.1, h: 0.32, fontFace: F, fontSize: 12, color: EMBER, bold: true, charSpacing: 2, isTextBox: true, margin: 0 });
  s.addText(title, { x: 0.6, y: 0.6, w: 12.1, h: 0.85, fontFace: FH, fontSize: 32, color: INK, bold: true, isTextBox: true, margin: 0 });
  return s;
}
function foot(s) {
  s.addText(`Percolation in the AI Capital Stack  ·  VSIM'26  ·  ${PAGE}`, { x: 0.6, y: 7.08, w: 12.1, h: 0.3, fontFace: F, fontSize: 9, color: GREY, isTextBox: true, margin: 0 });
}

// ---------- 1 TITLE ----------
let s = darkSlide();
s.addImage({ path: "slides_fig/network.png", x: 7.3, y: 1.2, w: 5.7, h: 4.2, transparency: 25 });
s.addText("Percolation in the\nAI Capital Stack", { x: 0.7, y: 1.7, w: 7.2, h: 2.2, fontFace: FH, fontSize: 44, color: WHITE, bold: true, isTextBox: true, margin: 0 });
s.addText("Network Fragility and the Market Price of Circular Financing", { x: 0.7, y: 3.95, w: 6.6, h: 0.9, fontFace: F, fontSize: 19, color: "CADCFC", isTextBox: true, margin: 0 });
s.addText("Boyan Davidov  ·  VSIM'26, Ravda  ·  September 2026", { x: 0.7, y: 6.3, w: 8, h: 0.4, fontFace: F, fontSize: 14, color: "9AA5B1", isTextBox: true, margin: 0 });

// ---------- 2 MOTIVATION ----------
s = lightSlide("Everyone has seen the diagram. Nobody has measured it.", "Motivation");
const stats = [
  ["$46bn", "of cross-equity stakes among 11 firms", EMBER],
  ["$879bn", "of multi-year purchase commitments in one loop", STEEL],
  ["$1.5tn", "projected financing gap bridged by credit markets", ORANGE],
];
stats.forEach((t, i) => {
  s.addShape("roundRect", { x: 0.6 + i * 4.15, y: 1.9, w: 3.85, h: 2.3, fill: { color: LIGHT }, rectRadius: 0.08, line: { type: "none" } });
  s.addText(t[0], { x: 0.6 + i * 4.15, y: 2.1, w: 3.85, h: 1.0, fontFace: FH, fontSize: 44, color: t[2], bold: true, align: "center", isTextBox: true });
  s.addText(t[1], { x: 0.85 + i * 4.15, y: 3.15, w: 3.35, h: 0.9, fontFace: F, fontSize: 14, color: INK, align: "center", isTextBox: true });
});
s.addText([
  { text: "Chip vendors finance model labs, who commit to clouds, who buy chips. Commentary calls it a bubble or dismisses it — ", options: {} },
  { text: "qualitatively", options: { italic: true } },
  { text: ". We treat the diagram as a weighted directed graph and put numbers on it: centrality, circularity, cascade size, and the market price of each.", options: {} },
], { x: 0.6, y: 4.7, w: 12.1, h: 1.5, fontFace: F, fontSize: 17, color: INK, isTextBox: true, margin: 0 });
foot(s);

// ---------- 3 METHOD ----------
s = lightSlide("Four instruments on one graph", "Method");
const rows = [
  ["1", "Eigenvector centrality", "Where does the money converge? Identifies the hub of the flow graph.", STEEL],
  ["2", "Revenue circularity ratio", "New metric: share of a firm's revenue funded by counterparties it itself finances (\u22643 hops), against total revenue incl. non-network business.", EMBER],
  ["3", "DebtRank (Battiston et al. 2012)", "Distress propagation on exposures scaled by equity capital: who is systemic?", ORANGE],
  ["4", "Threshold cascade + fuel index", "Discrete balance-sheet contagion (a node fails when losses exceed equity) and a dryness index from audited cash flows \u2014 the forest and how dry it is.", "7D3C98"],
];
rows.forEach((r, i) => {
  const y = 1.75 + i * 1.32;
  s.addShape("ellipse", { x: 0.65, y: y, w: 0.62, h: 0.62, fill: { color: r[3] }, line: { type: "none" } });
  s.addText(r[0], { x: 0.65, y: y, w: 0.62, h: 0.62, fontFace: FH, fontSize: 22, color: WHITE, bold: true, align: "center", valign: "middle", isTextBox: true, margin: 0 });
  s.addText(r[1], { x: 1.5, y: y - 0.06, w: 11.0, h: 0.42, fontFace: F, fontSize: 18, color: INK, bold: true, isTextBox: true, margin: 0 });
  s.addText(r[2], { x: 1.5, y: y + 0.36, w: 11.2, h: 0.8, fontFace: F, fontSize: 13.5, color: GREY, isTextBox: true, margin: 0 });
});
foot(s);


// ---------- GT1 THE GRAPH, FORMALLY ----------
s = lightSlide("The graph, formally", "Graph theory \u00b7 1/4");
s.addText([
  { text: "G = (V, E): a weighted directed graph\n", options: { bold: true, fontSize: 16 } },
  { text: `|V| = ${D.graph.n} vertices, |E| = ${D.graph.e} directed edges. Direction = the direction money or risk moves.\n\n`, options: {} },
  { text: "Vertex classes\n", options: { bold: true } },
  { text: "chip suppliers (NVDA, AMD) \u00b7 clouds (MSFT, AMZN, GOOGL, META, ORCL) \u00b7 neoclouds (CRWV, NEBIUS) \u00b7 model labs (OPENAI, ANTHROPIC, XAI) \u00b7 capital providers (SOFTBANK, PRIVCRED)\n\n", options: {} },
  { text: "Edge kinds (4)\n", options: { bold: true } },
  { text: "commitment", options: { bold: true, color: STEEL } }, { text: "  purchaser \u2192 provider   (OPENAI \u2192 ORCL, $300bn/5y)\n", options: {} },
  { text: "equity", options: { bold: true, color: ORANGE } }, { text: "  investor \u2192 investee   (AMZN \u2192 OPENAI, $50bn paid)\n", options: {} },
  { text: "debt", options: { bold: true, color: GREY } }, { text: "  lender \u2192 borrower   (PRIVCRED \u2192 ORCL, $14bn Michigan)\n", options: {} },
  { text: "guarantee", options: { bold: true, color: EMBER } }, { text: "  guarantor \u2192 obligor   (NVDA \u2192 OPENAI, $105bn capped)", options: {} },
], { x: 0.6, y: 1.65, w: 6.3, h: 5.3, fontFace: F, fontSize: 13, color: INK, isTextBox: true, margin: 0, valign: "top" });
s.addShape("roundRect", { x: 7.2, y: 1.65, w: 5.5, h: 5.3, fill: { color: LIGHT }, rectRadius: 0.08, line: { type: "none" } });
s.addText([
  { text: "Structure\n", options: { bold: true, fontSize: 16 } },
  { text: "No root: the graph is cyclic, not a tree.\n\n", options: {} },
  { text: "In-hub  ", options: { bold: true, color: EMBER } }, { text: "NVDA: in-degree 7, weighted inflow $101bn/yr \u2014 every chip dollar converges here.\n\n", options: {} },
  { text: "Out-source  ", options: { bold: true, color: STEEL } }, { text: "OPENAI: out-degree 5, $155bn/yr of outgoing commitments; receives purchase commitments from no one.\n\n", options: {} },
  { text: "Pure sources  ", options: { bold: true, color: GREY } }, { text: "SOFTBANK, PRIVCRED (in-degree 0).  ", options: {} },
  { text: "Sink  ", options: { bold: true, color: GREY } }, { text: "AMD (out-degree 0).\n\n", options: {} },
  { text: "Cycles  ", options: { bold: true, color: ORANGE } }, { text: "e.g. NVDA \u2192 OPENAI \u2192 ORCL \u2192 NVDA. Measured by the 3-hop circularity ratio.\n\n", options: {} },
  { text: `density ${D.graph.density} \u00b7 \u03ba = \u27e8k\u00b2\u27e9/\u27e8k\u27e9 = ${D.graph.kappa} \u00b7 one connected component (S = 1)`, options: { bold: true } },
], { x: 7.5, y: 1.85, w: 4.95, h: 5.0, fontFace: F, fontSize: 12.5, color: INK, isTextBox: true, margin: 0, valign: "top" });
foot(s);

// ---------- GT2 NODES ----------
s = lightSlide("The 14 vertices and what we measure on each", "Graph theory \u00b7 2/4");
const hdr = ["node", "class", "value $bn", "equity $bn", "in / out", "eig. centr.", "circularity", "DebtRank", "dryness", "exposure/equity"];
const nodeRows = [hdr.map(h => ({ text: h, options: { bold: true, fill: { color: INK }, color: WHITE, align: "center", fontSize: 10 } }))];
D.nodes.forEach(n => {
  const hi = (v, thr, col) => ({ text: String(v), options: { align: "center", color: v >= thr ? col : INK, bold: v >= thr } });
  nodeRows.push([
    { text: n.node, options: { bold: true } }, { text: n.cls.replace("_", " ") },
    { text: n.value.toLocaleString(), options: { align: "center" } }, { text: String(n.capital), options: { align: "center" } },
    { text: `${n.indeg} / ${n.outdeg}`, options: { align: "center" } },
    hi(n.eigc, 0.2, EMBER), hi(n.circ, 0.6, STEEL), hi(n.debtrank, 0.3, EMBER), hi(n.dry, 0.9, ORANGE), hi(n.vul, 1.0, EMBER),
  ]);
});
s.addTable(nodeRows, { x: 0.5, y: 1.55, w: 12.3, colW: [1.25, 1.3, 1.15, 1.15, 1.0, 1.25, 1.25, 1.15, 1.05, 1.75], rowH: 0.33, fontFace: F, fontSize: 10, color: INK, border: { type: "solid", color: "DDDDDD", pt: 0.5 }, valign: "middle" });
s.addText("value = market cap or last-round valuation; equity = book equity (default barrier proxy); in/out = unweighted degree in the money-flow graph. Bold marks the extremes discussed in the talk. Placeholders flagged in nodes.csv.", { x: 0.5, y: 6.55, w: 12.3, h: 0.45, fontFace: F, fontSize: 10, color: GREY, italic: true, isTextBox: true, margin: 0, valign: "top" });
foot(s);

// ---------- GT3 EDGE WEIGHTS & MATRICES ----------
s = lightSlide("Edge weights: from disclosures to two matrices", "Graph theory \u00b7 3/4");
s.addShape("roundRect", { x: 0.6, y: 1.6, w: 5.6, h: 5.35, fill: { color: LIGHT }, rectRadius: 0.08, line: { type: "none" } });
s.addText([
  { text: "Annualised flow\n", options: { bold: true } },
  { text: "f = amount / years        (multi-year totals \u00f7 term)\n\n", options: {} },
  { text: "Money-flow matrix F  (who pays whom)\n", options: { bold: true, color: STEEL } },
  { text: "F[payer, receiver] += f          guarantees excluded (no cash moves)\n\n", options: {} },
  { text: "Exposure matrix X  (who loses if a counterparty fails)\n", options: { bold: true, color: EMBER } },
  { text: "commitment:   X[receiver, payer]     += f \u00b7 1.0\n", options: {} },
  { text: "equity:           X[investor, investee]  += f \u00b7 1.0    (first loss)\n", options: {} },
  { text: "debt:               X[lender, borrower]   += f \u00b7 (1 \u2212 R),  R = 40% recovery\n", options: {} },
  { text: "guarantee:     X[guarantor, obligor]   += f \u00b7 \u03b4,        \u03b4 = 30% expected draw\n\n", options: {} },
  { text: "DebtRank impact matrix\n", options: { bold: true, color: ORANGE } },
  { text: "W\u1d62\u2c7c = min(1, X\u1d62\u2c7c / E\u1d62)        loss to i per unit distress of j, in units of i\u2019s equity\n\n", options: {} },
  { text: `${Math.round(D.graph.verified_edges*100)}% of edges verified against filings = ${Math.round(D.graph.verified_flow*100)}% of flow by value; the rest are flagged estimates.`, options: { italic: true, color: GREY, fontSize: 11 } },
], { x: 0.85, y: 1.8, w: 5.15, h: 5.0, fontFace: F, fontSize: 12, color: INK, isTextBox: true, margin: 0, valign: "top" });
const eh = ["payer", "receiver", "kind", "total $bn", "yrs", "f $bn/yr", "exposure to", "X $bn", "source"];
const eRows = [eh.map(h => ({ text: h, options: { bold: true, fill: { color: INK }, color: WHITE, align: "center", fontSize: 9.5 } }))];
D.top_edges.forEach(e => eRows.push([
  { text: e.payer, options: { bold: true } }, { text: e.receiver },
  { text: e.kind, options: { color: { commitment: STEEL, equity: ORANGE, debt: GREY, guarantee: EMBER }[e.kind], bold: true } },
  { text: String(e.amount_bn), options: { align: "center" } }, { text: String(e.years), options: { align: "center" } },
  { text: String(e.flow), options: { align: "center" } }, { text: e.holder, options: { align: "center" } },
  { text: String(e.exposure), options: { align: "center", bold: true } }, { text: e.verified === "Y" ? "\u2713" : "est.", options: { align: "center", color: e.verified === "Y" ? INK : GREY } },
]));
s.addTable(eRows, { x: 6.45, y: 1.6, w: 6.4, colW: [0.9, 0.9, 0.95, 0.72, 0.42, 0.72, 0.85, 0.52, 0.42], rowH: 0.34, fontFace: F, fontSize: 9.5, color: INK, border: { type: "solid", color: "DDDDDD", pt: 0.5 }, valign: "middle" });
s.addText("The nine largest edges by annual flow. Note the guarantee: $105bn nominal, no cash flow, $31.5bn expected exposure carried by NVDA against $95bn of book equity.", { x: 6.45, y: 5.45, w: 6.4, h: 0.8, fontFace: F, fontSize: 10.5, color: GREY, italic: true, isTextBox: true, margin: 0, valign: "top" });
foot(s);

// ---------- GT4 FORMULAS ----------
s = lightSlide("Three instruments, three formulas", "Graph theory \u00b7 4/4");
const box = (x, title, col, body) => {
  s.addShape("roundRect", { x: x, y: 1.6, w: 3.95, h: 5.35, fill: { color: LIGHT }, rectRadius: 0.08, line: { type: "none" } });
  s.addText(title, { x: x + 0.25, y: 1.75, w: 3.5, h: 0.45, fontFace: F, fontSize: 15, bold: true, color: col, isTextBox: true, margin: 0, valign: "top" });
  s.addText(body, { x: x + 0.25, y: 2.25, w: 3.5, h: 4.6, fontFace: F, fontSize: 11.5, color: INK, isTextBox: true, margin: 0, valign: "top" });
};
box(0.6, "Eigenvector centrality", EMBER, [
  { text: "x\u1d62 = (1/\u03bb) \u2211\u2c7c F\u2c7c\u1d62 x\u2c7c   \u21d4   F\u1d40x = \u03bbx\n\n", options: { bold: true } },
  { text: "A vertex is important if the vertices paying it are important. Perron\u2013Frobenius: F is non-negative and irreducible, so the largest eigenvalue \u03bb\u2098\u2090\u2093 has a unique, strictly positive eigenvector \u2014 that vector is the centrality.\n\n", options: {} },
  { text: `\u03bb\u2098\u2090\u2093 = ${D.graph.lambda_max} ($bn/yr)\n`, options: {} },
  { text: "NVDA 0.25 \u00b7 OPENAI 0.23 \u00b7 ORCL 0.11 \u00b7 MSFT 0.08\n\n", options: { bold: true, color: EMBER } },
  { text: "Answers: where does the money converge?", options: { italic: true, color: GREY } },
]);
box(4.68, "DebtRank (Battiston et al. 2012)", ORANGE, [
  { text: "h\u1d62(t+1) = min{1, h\u1d62(t) + \u2211\u2c7c\u2208D(t) W\u1d62\u2c7c h\u2c7c(t)}\n\n", options: { bold: true } },
  { text: "Distress h \u2208 [0,1] propagates through W; each node transmits once (states: undistressed \u2192 distressed \u2192 inactive). The DebtRank of j is the value-weighted distress its failure induces:\n\n", options: {} },
  { text: "R\u2c7c = \u2211\u1d62 v\u1d62 h\u1d62(T) \u2212 v\u2c7c\n\n", options: { bold: true } },
  { text: "OPENAI 0.37 \u00b7 ORCL 0.07 \u00b7 MSFT 0.06 \u00b7 NVDA 0.00\n\n", options: { bold: true, color: ORANGE } },
  { text: "Answers: whose failure spreads? \u2014 a different vertex.", options: { italic: true, color: GREY } },
]);
box(8.76, "Revenue circularity (new)", STEEL, [
  { text: "circ(i) = \u2211\u2c7c\u2208C\u1d62 F\u2c7c\u1d62 / R\u1d62\n\n", options: { bold: true } },
  { text: "C\u1d62 = vertices reachable from i within 3 hops of the money graph; R\u1d62 = total revenue including business outside the network.\n\nThe share of i\u2019s revenue that i itself, directly or indirectly, finances \u2014 the same dollar counted twice, made measurable.\n\n", options: {} },
  { text: "OPENAI 0.67 \u00b7 CRWV 0.67 \u00b7 NVDA 0.64 \u00b7 ORCL 0.48 \u00b7 MSFT 0.14 \u00b7 META, AMD 0.00\n\n", options: { bold: true, color: STEEL } },
  { text: "Answers: how self-referential is the revenue?", options: { italic: true, color: GREY } },
]);
foot(s);


// ---------- GT4b WORKED EXAMPLE: COREWEAVE ----------
s = lightSlide("Worked example: CoreWeave, from six edges to a DebtRank", "Graph theory \u00b7 worked example");
const ceH = ["edge", "kind", "total $bn", "yrs", "f $bn/yr", "src"];
const ceRows = [ceH.map(h => ({ text: h, options: { bold: true, fill: { color: INK }, color: WHITE, align: "center", fontSize: 9.5 } }))];
[["OPENAI \u2192 CRWV", "commitment", "22.4", "5", "4.48", "\u2713"],
 ["NVDA \u2192 CRWV", "commitment", "6.3", "4", "1.58", "\u2713"],
 ["NVDA \u2192 CRWV", "equity (~7%)", "4.0", "1", "4.00", "\u2713"],
 ["CRWV \u2192 OPENAI", "equity", "0.35", "1", "0.35", "\u2713"],
 ["CRWV \u2192 NVDA", "commitment", "40", "5", "8.00", "est."],
 ["PRIVCRED \u2192 CRWV", "debt", "20", "5", "4.00", "est."]].forEach(r => ceRows.push([
  { text: r[0], options: { bold: true } },
  { text: r[1], options: { color: { commitment: STEEL, equity: ORANGE, debt: GREY }[r[1].split(" ")[0]], bold: true } },
  { text: r[2], options: { align: "center" } }, { text: r[3], options: { align: "center" } },
  { text: r[4], options: { align: "center", bold: true } }, { text: r[5], options: { align: "center", color: r[5] === "\u2713" ? INK : GREY } },
]));
s.addTable(ceRows, { x: 0.6, y: 1.55, w: 6.0, colW: [1.7, 1.25, 0.85, 0.5, 0.95, 0.75], rowH: 0.3, fontFace: F, fontSize: 9.5, color: INK, border: { type: "solid", color: "DDDDDD", pt: 0.5 }, valign: "middle" });
s.addShape("roundRect", { x: 0.6, y: 3.85, w: 6.0, h: 3.1, fill: { color: LIGHT }, rectRadius: 0.08, line: { type: "none" } });
s.addText([
  { text: "F \u2014 money in (column CRWV)\n", options: { bold: true, color: STEEL } },
  { text: "NVDA 5.58 + OPENAI 4.48 + PRIVCRED 4.00 = 14.06 $bn/yr;   money out: NVDA 8.00, OPENAI 0.35\n\n", options: {} },
  { text: "Circularity\n", options: { bold: true, color: STEEL } },
  { text: "reachable from CRWV in \u2264 3 hops: NVDA, OPENAI \u2014 not PRIVCRED (in-degree 0, a pure source)\n", options: {} },
  { text: "circ = (5.58 + 4.48) / (14.06 + 1.0 outside the network) = 10.06 / 15.06 = ", options: {} },
  { text: "0.67", options: { bold: true, color: STEEL, fontSize: 14 } },
  { text: "\ntwo-thirds of CoreWeave\u2019s revenue comes from counterparties it is itself paying", options: { italic: true, color: GREY } },
], { x: 0.85, y: 4.0, w: 5.55, h: 2.9, fontFace: F, fontSize: 11, color: INK, isTextBox: true, margin: 0, valign: "top" });

s.addShape("roundRect", { x: 6.9, y: 1.55, w: 5.9, h: 2.2, fill: { color: LIGHT }, rectRadius: 0.08, line: { type: "none" } });
s.addText([
  { text: "X \u2014 exposure (direction flips by kind)\n", options: { bold: true, color: EMBER } },
  { text: "CRWV loses:  OPENAI 4.48 + 0.35 = 4.83,  NVDA 1.58  \u2192  6.41 / equity 5 = ", options: {} },
  { text: "vulnerability 1.28\n", options: { bold: true, color: EMBER } },
  { text: "others lose if CRWV fails:  NVDA 8.0 + 4.0 = 12.0,  PRIVCRED 4.0 \u00d7 (1 \u2212 40%) = 2.4\n\n", options: {} },
  { text: "W = min(1, X / holder\u2019s equity)\n", options: { bold: true, color: ORANGE } },
  { text: "W[CRWV, OPENAI] = 4.83/5 = 0.97   W[CRWV, NVDA] = 0.32   |   W[NVDA, CRWV] = 12/95 = 0.13   W[PRIVCRED, CRWV] = 0.03", options: {} },
], { x: 7.15, y: 1.7, w: 5.45, h: 2.0, fontFace: F, fontSize: 10.5, color: INK, isTextBox: true, margin: 0, valign: "top" });

s.addShape("roundRect", { x: 6.9, y: 3.85, w: 5.9, h: 3.1, fill: { color: LIGHT }, rectRadius: 0.08, line: { type: "none" } });
s.addText([
  { text: "DebtRank, traced\n", options: { bold: true, color: ORANGE } },
  { text: "shock h(CRWV) = 1 \u2192 round 1: NVDA 0.126, PRIVCRED 0.03 \u2192 round 2: nothing \u2014 nobody holds exposure to Nvidia.\n", options: {} },
  { text: "R(CRWV) = 0.126 \u00d7 26% (Nvidia\u2019s share of network value) + \u2026 = ", options: {} },
  { text: "0.035", options: { bold: true, color: ORANGE, fontSize: 14 } },
  { text: "   highly vulnerable, not systemic\n\n", options: { italic: true, color: GREY } },
  { text: "Contrast: shock h(OPENAI) = 1\n", options: { bold: true, color: EMBER } },
  { text: "round 1 hits seven nodes at once \u2014 ORCL saturates (60/21 > 1), CRWV 0.97, NVDA 0.65 (stake + guarantee), AMZN 0.23, MSFT 0.18. Round 2: ORCL and CRWV stop paying for chips \u2192 NVDA goes to ", options: {} },
  { text: "1.0", options: { bold: true, color: EMBER } },
  { text: ".   R(OPENAI) = ", options: {} },
  { text: "0.371, of which Nvidia alone 0.263", options: { bold: true, color: EMBER } },
  { text: " \u2014 the crystallisation result in one propagation.", options: {} },
], { x: 7.15, y: 4.0, w: 5.45, h: 2.9, fontFace: F, fontSize: 10.5, color: INK, isTextBox: true, margin: 0, valign: "top" });
s.addText("Equity figures as presented in September (FY2025 balance sheets). With Nvidia\u2019s July-2026 equity of $229bn: W[NVDA, CRWV] = 0.05, R(CRWV) = 0.015, R(OPENAI) = 0.20.", { x: 0.6, y: 6.72, w: 12.1, h: 0.3, fontFace: F, fontSize: 9, italic: true, color: GREY, isTextBox: true, margin: 0 });
foot(s);

// ---------- GT5 PERCOLATION METRICS ----------
s = lightSlide("Percolation: the metrics and the numbers that matter", "Key values");
s.addShape("roundRect", { x: 0.6, y: 1.6, w: 6.0, h: 5.35, fill: { color: LIGHT }, rectRadius: 0.08, line: { type: "none" } });
s.addText([
  { text: "Network state (Erd\u0151s\u2013R\u00e9nyi / Molloy\u2013Reed)\n", options: { bold: true, fontSize: 14 } },
  { text: "density = |E| / (n(n\u22121)/2)       \u03ba = \u27e8k\u00b2\u27e9 / \u27e8k\u27e9       S = giant component / n\n", options: {} },
  { text: "Molloy\u2013Reed criterion: a giant component exists iff \u03ba > 2.\n\n", options: {} },
  { text: "Threshold cascade (discrete)\n", options: { bold: true, fontSize: 14 } },
  { text: "node i fails  \u21d4  L\u1d62 > E\u1d62,   where losses accumulate as\n", options: {} },
  { text: "L\u1d62 = s\u00b7\u2211\u2097\u2090\u1d66 C[lab, i]  +  \u2211\u2093 failed [ C[x,i] + Q[i,x] + (1\u2212R)\u00b7D[i,x] + \u03b4\u00b7G[i,x] ]\n", options: {} },
  { text: "s = end-demand shock; m = years of commitments crystallising at once (scales C and D).\n\n", options: {} },
  { text: "Fuel layer\n", options: { bold: true, fontSize: 14 } },
  { text: "dryness(i) = [ (capex\u1d62 + fixed charges\u1d62 \u2212 OCF\u1d62) / (capex\u1d62 + fixed charges\u1d62) ]\u2080\u00b9\n", options: {} },
  { text: "vulnerability(i) = \u2211\u2c7c X\u1d62\u2c7c / E\u1d62\n\n", options: {} },
  { text: "Market-implied forest (daily)\n", options: { bold: true, fontSize: 14 } },
  { text: "63-day correlation network of 45 AI-complex equities, edge iff |\u03c1| \u2265 0.3; same \u03ba and S.", options: {} },
], { x: 0.85, y: 1.8, w: 5.6, h: 5.0, fontFace: F, fontSize: 11.5, color: INK, isTextBox: true, margin: 0, valign: "top" });
const kv = [
  ["one component, n = 14", "the deal graph itself has nothing to percolate; the percolation results are the weighted cascade (slides 14\u201315) and the correlation forest (slide 19) \u2014 different graphs", STEEL],
  ["s* = 0.34 \u2192 0.68", "demand-shock threshold: Oracle fails, cascade stops, 2% of value (0.34 on FY2025 equity as presented; 0.68 on the 2026 balance sheets)", EMBER],
  ["m \u2265 3  \u2192  29%", "refinancing crystallisation on FY2025 equity (+ CoreWeave + Nvidia via stopped chip commitments); on the 2026 balance sheets the hub is reached only from m = 7.25 \u2014 see the update slide", EMBER],
  ["\u03ba\u2098\u2090\u1d63\u2096\u2091\u209c = 18 (51st pct)", "AI equity network today; it crossed the 95th (30) into 2020, 2022, 2025", STEEL],
  ["ORCL: dry 0.50, vul 3.0 \u2192 1.5", "the one vertex in the danger quadrant on both axes (May-2026 equity $43bn)", ORANGE],
  ["NVDA: dry 0.00, vul 1.9 \u2192 0.77", "wired to the fire by a $105bn guarantee; below the line once July-2026 equity ($229bn) is used", ORANGE],
];
kv.forEach((r, i) => {
  const y = 1.6 + i * 0.9;
  s.addText(r[0], { x: 6.9, y: y, w: 5.9, h: 0.42, fontFace: FH, fontSize: 17, bold: true, color: r[2], isTextBox: true, margin: 0, valign: "top" });
  s.addText(r[1], { x: 6.9, y: y + 0.42, w: 5.9, h: 0.42, fontFace: F, fontSize: 11.5, color: INK, isTextBox: true, margin: 0, valign: "top" });
});
foot(s);

// ---------- 4 THE GRAPH ----------
s = lightSlide("The deal graph, measured", "Data");
s.addImage({ path: "slides_fig/network.png", x: 0.4, y: 1.55, w: 7.4, h: 5.3 });
s.addText([
  { text: "35 edges from disclosures & filings\n", options: { bold: true, color: INK } },
  { text: "OpenAI\u2192Oracle $300bn/5y \u00b7 \u2192Microsoft $250bn \u00b7 \u2192Amazon $138bn/8y \u00b7 \u2192AMD $90bn. Paid equity into OpenAI: Amazon $50bn, Nvidia $30bn, SoftBank $20bn, Microsoft $13bn.\n\n", options: {} },
  { text: "New edge type: the guarantee\n", options: { bold: true, color: EMBER } },
  { text: "Nvidia 10-Q, Note 10: $105bn capped contingent guarantee of OpenAI's Ohio lease & power obligations \u2014 the network's safest node wiring itself to its most systemic one.\n\n", options: {} },
  { text: "46% of edges verified (69% of flow by value); the rest are flagged estimates \u2014 every result inherits that.", options: { italic: true, color: GREY, fontSize: 12 } },
], { x: 8.0, y: 1.8, w: 4.8, h: 5.0, fontFace: F, fontSize: 13.5, color: INK, isTextBox: true, margin: 0 });
foot(s);

// ---------- 5 TWO KEYSTONES ----------
s = lightSlide("Centrality and systemic impact name different firms", "Result 1");
const half = (x, name, num, lbl, col, desc) => {
  s.addShape("roundRect", { x: x, y: 1.8, w: 5.9, h: 4.4, fill: { color: LIGHT }, rectRadius: 0.08, line: { type: "none" } });
  s.addText(lbl, { x: x + 0.4, y: 2.05, w: 5.1, h: 0.4, fontFace: F, fontSize: 15, color: GREY, bold: true, isTextBox: true, margin: 0 });
  s.addText(name, { x: x + 0.4, y: 2.5, w: 5.1, h: 0.95, fontFace: FH, fontSize: 48, color: col, bold: true, isTextBox: true, margin: 0 });
  s.addText(num, { x: x + 0.4, y: 3.55, w: 5.1, h: 0.5, fontFace: F, fontSize: 17, color: INK, bold: true, isTextBox: true, margin: 0 });
  s.addText(desc, { x: x + 0.4, y: 4.15, w: 5.1, h: 1.8, fontFace: F, fontSize: 13.5, color: INK, isTextBox: true, margin: 0 });
};
half(0.6, "NVIDIA", "eigenvector centrality 0.25 \u2014 highest", "THE HUB (where money converges)", EMBER,
  "Every chip dollar flows here. Yet its DebtRank is \u2248 0: nobody's revenue depends on Nvidia paying. The hub of the flow graph is almost irrelevant to the contagion graph.");
half(6.8, "OPENAI", "DebtRank 0.37 \u2014 highest", "THE SYSTEMIC NODE (whose failure spreads)", STEEL,
  "It receives commitments from no one and makes them to everyone: ~$150bn/yr of obligations against \u2212$49bn/yr operating cash. Barclays: Oracle CDS now trades as the market's proxy for exactly this node's execution.");
s.addText("One slide, one point: \u201cwho is central?\u201d and \u201cwho is dangerous?\u201d are different questions with different answers.", { x: 0.6, y: 6.4, w: 12.1, h: 0.5, fontFace: F, fontSize: 15, italic: true, color: GREY, isTextBox: true, margin: 0 });
foot(s);

// ---------- 6 CIRCULARITY ----------
s = lightSlide("Revenue circularity: the same dollar, counted twice", "Result 2");
s.addImage({ path: "slides_fig/circularity.png", x: 0.5, y: 1.7, w: 7.6, h: 5.0 });
s.addText([
  { text: "circ(i) = ", options: { bold: true } },
  { text: "inflows from counterparties reachable from i within 3 hops of the money graph, over total revenue including non-network business.\n\n", options: {} },
  { text: "OpenAI 0.67 \u00b7 CoreWeave 0.67 \u00b7 Nvidia 0.64\nOracle 0.48 \u00b7 Microsoft 0.14 \u00b7 Meta & AMD 0.00\n\n", options: { bold: true, color: STEEL } },
  { text: "Two AI-sector firms with zero circularity (AMD, Meta) give the empirical test its control group inside the sector.", options: { italic: true, color: GREY } },
], { x: 8.2, y: 2.0, w: 4.6, h: 4.6, fontFace: F, fontSize: 14, color: INK, isTextBox: true, margin: 0 });
foot(s);

// ---------- 7 FUEL QUADRANT (hero) ----------
s = lightSlide("The forest, and how dry it is", "The two-layer thesis \u00b7 as presented in September (FY2025 equity)");
s.addImage({ path: "slides_fig/fuel_sep.png", x: 0.5, y: 1.55, w: 8.2, h: 5.5 });
s.addText([
  { text: "Topology says how far a fire travels.\nFuel says whether one starts.\n\n", options: { bold: true, fontSize: 16 } },
  { text: "Hyperscalers: wet and insulated.\nLabs: bone dry, but nobody's creditor.\n\n", options: {} },
  { text: "Three names leave the safe zone:\n", options: { bold: true } },
  { text: "ORCL", options: { bold: true, color: STEEL } },
  { text: " 3.0\u00d7 equity exposed, half its bill uncovered\n", options: {} },
  { text: "CRWV", options: { bold: true, color: "7D3C98" } },
  { text: " dry and exposed at once\n", options: {} },
  { text: "NVDA", options: { bold: true, color: EMBER } },
  { text: " zero dryness \u2014 but the $105bn guarantee lifts exposure to 1.9\u00d7 its equity", options: {} },
], { x: 8.85, y: 1.9, w: 4.0, h: 5.2, fontFace: F, fontSize: 13.5, color: INK, isTextBox: true, margin: 0 });
foot(s);

// ---------- 8 DEMAND SHOCK ----------
s = lightSlide("A demand shock does not cascade", "Result 3 \u00b7 as presented in September (FY2025 equity)");
s.addImage({ path: "slides_fig/cascade_sep.png", x: 0.5, y: 1.7, w: 7.8, h: 5.1 });
s.addText([
  { text: "Cut end-user AI revenue by s \u2208 [0,1].\n\n", options: {} },
  { text: "Threshold at s \u2248 0.34:\nOracle fails \u2014 and the cascade stops.\n\n", options: { bold: true, fontSize: 16, color: EMBER } },
  { text: "2% of network value. Nothing else breaks even at s = 1: contagion dies at well-capitalised balance sheets.\n\n", options: {} },
  { text: "An AI bust is an equity event with idiosyncratic credit casualties.", options: { italic: true, bold: true } },
], { x: 8.5, y: 2.0, w: 4.3, h: 4.8, fontFace: F, fontSize: 14, color: INK, isTextBox: true, margin: 0 });
foot(s);

// ---------- 9 REFINANCING SHOCK ----------
s = lightSlide("\u2026but a refinancing shock can reach the hub", "Result 4 \u00b7 as presented in September (FY2025 equity)");
s.addImage({ path: "slides_fig/crystal_sep.png", x: 0.5, y: 1.7, w: 7.8, h: 5.1 });
s.addText([
  { text: "Let m years of commitments crystallise at once (a refinancing window, not a demand event).\n\n", options: {} },
  { text: "m \u2265 3: the cascade jumps \u2014\nOracle + CoreWeave + Nvidia,\n29% of network value.\n", options: { bold: true, fontSize: 16, color: EMBER } },
  { text: "\nThree years of chip commitments from Oracle ($72bn) and CoreWeave ($24bn) stop at once and exhaust Nvidia's $95bn of equity. The guarantee is the channel in a different scenario: an OpenAI default, where stake + guarantee = $61.5bn and the hub fails at m \u2265 1.25.\n\n", options: {} },
  { text: "Sensitivity: the refinancing boundary moves with Nvidia's book equity alone (m* = 2.25 at $60bn, 4 at $130bn); the default scenario moves with the guarantee-draw rate.", options: { italic: true, color: GREY, fontSize: 12 } },
], { x: 8.5, y: 1.9, w: 4.3, h: 5.1, fontFace: F, fontSize: 14, color: INK, isTextBox: true, margin: 0 });
foot(s);

// ---------- 9b UPDATE: 2026 BALANCE SHEETS ----------
s = lightSlide("Update: on the 2026 balance sheets the hub is out of reach", "November update \u00b7 equity from the quarters filed to August 2026");
s.addImage({ path: "slides_fig/crystal.png", x: 0.5, y: 1.7, w: 7.8, h: 5.1 });
s.addText([
  { text: "The September model used FY2025 book equity. The filed 2026 figures are higher: ", options: {} },
  { text: "Nvidia $229bn (was 95), Oracle $43bn (was 21), Microsoft 442, Alphabet 640, Amazon 552.\n\n", options: { bold: true } },
  { text: "Demand shock: Oracle fails at s \u2248 0.68, not 0.34; still 2.5% of value at s = 1.\n\n", options: {} },
  { text: "Refinancing: within the five-year term of the commitments, failed value stays at 2\u20133% (Oracle, then CoreWeave). Nvidia is reached only from m = 7.25.\n\n", options: { bold: true, color: EMBER } },
  { text: "OpenAI default: stake + guarantee = $61.5bn against $229bn of equity; the hub fails only with a 100% draw and m \u2265 3.\n\n", options: {} },
  { text: "A year of retained earnings moved the hub out of reach \u2014 which is what Nvidia\u2019s CDS (+6 bp in the drawdown) also says.", options: { italic: true, color: GREY, fontSize: 12 } },
], { x: 8.5, y: 1.8, w: 4.3, h: 5.2, fontFace: F, fontSize: 12.5, color: INK, isTextBox: true, margin: 0 });
foot(s);

// ---------- 10 VIDEO ----------
s = darkSlide();
s.addText("Two scenarios, animated", { x: 0.6, y: 0.35, w: 12.1, h: 0.6, fontFace: FH, fontSize: 26, color: WHITE, bold: true, isTextBox: true, margin: 0 });
s.addText("Left: the forest, coloured by dryness. Right: network equity vs. credit, with NASDAQ 2000\u201302 as a ghost.", { x: 0.6, y: 0.95, w: 12.1, h: 0.4, fontFace: F, fontSize: 13, color: "9AA5B1", isTextBox: true, margin: 0 });
s.addMedia({ type: "video", path: "ai_feuer_vsim.mp4", x: 1.15, y: 1.45, w: 11.0, h: 6.19 });

// ---------- 11 MARKET CHECK: LEVELS ----------
s = lightSlide("The market already prices the nodes, not the network", "Market evidence");
s.addChart(P.ChartType.bar, [{
  name: "5y CDS, mid-Aug 2026 (bps)",
  labels: ["NVDA", "CSCO", "GOOGL", "META", "IBM", "AMD", "INTU", "CRWV"],
  values: [20, 28, 36, 48, 59, 78, 86, 390],
}], {
  x: 0.5, y: 1.8, w: 7.6, h: 4.9, barDir: "bar",
  chartColors: [STEEL, GREY, STEEL, STEEL, GREY, EMBER, GREY, "7D3C98"],
  chartColorsOpacity: 90, showLegend: false, showTitle: false,
  showValue: true, dataLabelPosition: "outEnd", dataLabelColor: INK, dataLabelFontSize: 12,
  catAxisLabelColor: INK, valAxisLabelColor: GREY,
  valGridLine: { color: "DDDDDD", size: 0.5 }, catGridLine: { style: "none" },
});
s.addText([
  { text: "CoreWeave: 390bp.\nNvidia: 20bp.\n\n", options: { bold: true, fontSize: 18 } },
  { text: "And the missing series is the loudest: Oracle CDS \u2014 no longer quoted to us, elevated by market convention to ", options: {} },
  { text: "the", options: { italic: true } },
  { text: " AI-credit proxy (Barclays, Jul 2026). Its 10y curve widened 30bp Jul\u2192Aug while Microsoft's moved 3.", options: {} },
], { x: 8.4, y: 2.1, w: 4.4, h: 4.5, fontFace: F, fontSize: 14, color: INK, isTextBox: true, margin: 0 });
foot(s);

// ---------- 12 MARKET CHECK: DDD ----------
s = lightSlide("Is circularity itself priced? Four events, four nulls", "Market evidence");
s.addText("ΔCDS = αᵢ + λₜ + β₁ AI×Post + β₂ AI×Post×Circ + ε     (Bloomberg 5y CDS; treated NVDA, AMD, CRWV, META, GOOGL, MSFT, AMZN, SoftBank; controls IBM, CSCO, INTU)", { x: 0.6, y: 1.6, w: 12.1, h: 0.45, fontFace: F, fontSize: 12.5, color: INK, isTextBox: true, margin: 0 });
const tbl = [
  [{ text: "", options: { fill: { color: WHITE } } }, { text: "8 Jul\nchip selloff", options: { bold: true, align: "center" } }, { text: "27 Jul\ncapex / OpenAI credit", options: { bold: true, align: "center" } }, { text: "8 Oct\nfunding shock", options: { bold: true, align: "center", color: EMBER } }, { text: "4 Nov\ncorrection / moratoria", options: { bold: true, align: "center", color: EMBER } }],
  ["β₁  sector repricing", { text: "+8 bp (t 1.0)", options: { align: "center" } }, { text: "+11 bp (t 1.4)", options: { align: "center" } }, { text: "+20 bp (t 1.8)", options: { align: "center" } }, { text: "+22 bp (t 2.5)", options: { align: "center", bold: true } }],
  ["β₂  circularity premium", { text: "+33 bp (t 0.8)", options: { align: "center" } }, { text: "+17 bp (t 0.5)", options: { align: "center" } }, { text: "+17 bp (t 0.4)", options: { align: "center" } }, { text: "+24 bp (t 0.6)", options: { align: "center" } }],
  [{ text: "permutation p (β₂)", options: { bold: true } }, { text: "0.49", options: { bold: true, align: "center", color: EMBER } }, { text: "0.55", options: { bold: true, align: "center", color: EMBER } }, { text: "0.80", options: { bold: true, align: "center", color: EMBER } }, { text: "0.56", options: { bold: true, align: "center", color: EMBER } }],
  [{ text: "issuers (treated)", options: { color: GREY } }, { text: "9 (6)", options: { align: "center", color: GREY } }, { text: "9 (6)", options: { align: "center", color: GREY } }, { text: "10 (7)", options: { align: "center", color: GREY } }, { text: "10 (7)", options: { align: "center", color: GREY } }],
];
s.addTable(tbl, { x: 0.6, y: 2.2, w: 12.1, colW: [2.9, 2.3, 2.3, 2.3, 2.3], rowH: 0.52, fontFace: F, fontSize: 13, color: INK, border: { type: "solid", color: "DDDDDD", pt: 0.75 }, fill: { color: LIGHT }, valign: "middle" });
s.addText([
  { text: "The sector premium grows with every event — 8, 11, 20, 22 bp — and is significant by November. ", options: {} },
  { text: "The circularity premium is zero in all four", options: { bold: true } },
  { text: " (permutation p 0.49–0.80).\n\n", options: {} },
  { text: "Cleanest contrast, 7 Sep → 13 Nov: ", options: {} },
  { text: "AMD", options: { bold: true, color: ORANGE } }, { text: " (circularity 0, no guarantee) +47 bp;  ", options: {} },
  { text: "Nvidia", options: { bold: true, color: EMBER } }, { text: " (circularity 0.64, the $105bn guarantee) +6 bp. The market charges nodes for their balance sheets, not for their position in the graph.", options: {} },
], { x: 0.6, y: 5.3, w: 12.1, h: 1.7, fontFace: F, fontSize: 14, color: INK, isTextBox: true, margin: 0 });
foot(s);

// ---------- 13 FIRE WEATHER TODAY ----------
s = lightSlide("What the data said on 7 September: a dry node in a sparse forest", "Before \u00b7 presented in Ravda, before any turbulence in the markets");
s.addImage({ path: "slides_fig/fig_fire_weather_today.png", x: 0.4, y: 1.55, w: 12.5, h: 4.0 });
const fwRows = [
  ["193bp", "Oracle 5y CDS \u2014 98th percentile of its history; 3bp in 2024", EMBER],
  ["1.0", "Oracle Merton distance-to-default, from 2.8 in 2024 (Nvidia 8.0, Microsoft 6.7)", ORANGE],
  ["51st pct", "\u03ba of the AI correlation network: no contagion set-up; it crossed the 95th into 2020, 2022, 2025", STEEL],
];
fwRows.forEach((r, i) => {
  const x = 0.6 + i * 4.15;
  s.addText(r[0], { x: x, y: 5.7, w: 3.9, h: 0.6, fontFace: FH, fontSize: 26, color: r[2], bold: true, isTextBox: true, margin: 0 });
  s.addText(r[1], { x: x, y: 6.3, w: 3.9, h: 0.75, fontFace: F, fontSize: 11.5, color: INK, isTextBox: true, margin: 0 });
});
foot(s);


// ---------- 13b WHAT HAPPENED ----------
s = lightSlide("What happened: 7 September → 13 November", "After · Bloomberg, 13 Nov 2026");
s.addImage({ path: "slides_fig/fig_fire_before_after.png", x: 0.4, y: 1.5, w: 12.5, h: 3.85 });
const afterRows = [
  ["−26%", "equal-weight AI index, 6 Oct → 5 Nov — through the funding channel: 10y at 5.30%, a $38bn loan that would not syndicate", EMBER],
  ["−43% / −5%", "neoclouds vs hyperscalers since 7 Sep. The dry trees burned; the wet ones did not. Nvidia: −33% equity, +6 bp credit.", "7D3C98"],
  ["κ 21 → 27", "never above the 95th pct (31) it crossed into 2020, 2022, 2025: a 26% drawdown without a percolated forest", STEEL],
];
afterRows.forEach((r, i) => {
  const x = 0.6 + i * 4.15;
  s.addText(r[0], { x: x, y: 5.5, w: 3.9, h: 0.6, fontFace: FH, fontSize: 26, color: r[2], bold: true, isTextBox: true, margin: 0 });
  s.addText(r[1], { x: x, y: 6.1, w: 3.9, h: 0.95, fontFace: F, fontSize: 11, color: INK, isTextBox: true, margin: 0 });
});
foot(s);

// ---------- 13c THE LENDERS' MARK ----------
s = lightSlide("Where the fire stopped, and who saw it coming", "After · loans, options, the wall");
s.addImage({ path: "slides_fig/fig_lenders_wall.png", x: 0.4, y: 1.5, w: 12.5, h: 3.85 });
const lRows = [
  ["−1.4 pts", "$13.4bn of CoreWeave secured GPU loans, $-weighted, while equity fell 65% and CDS went to 539. Equity −⅔, unsecured −¼, secured −1–2%: the fire stopped at the collateral.", "7D3C98"],
  ["IV at record low", "Nvidia and CoreWeave 3m implied vol at the lowest level in their history on 6 Oct, the day of the peak; put skew ≈ 0. The options market did not know either.", EMBER],
  ["3.5× cash flow", "CoreWeave’s borrowings due in years 2–5 ($25bn; debt $52→$66bn in Q3). Oracle 0.7×, Nvidia 0.1× (though its debt tripled to $39bn). The wall is CoreWeave’s.", STEEL],
];
lRows.forEach((r, i) => {
  const x = 0.6 + i * 4.15;
  s.addText(r[0], { x: x, y: 5.5, w: 3.9, h: 0.6, fontFace: FH, fontSize: 24, color: r[2], bold: true, isTextBox: true, margin: 0 });
  s.addText(r[1], { x: x, y: 6.1, w: 3.9, h: 0.95, fontFace: F, fontSize: 10.5, color: INK, isTextBox: true, margin: 0 });
});
foot(s);

// ---------- 14 DID THE DIAGNOSTICS KNOW ----------
s = lightSlide("Did the diagnostics know? The signature, yes. The composite, no.", "Timing · one realisation");
s.addShape("roundRect", { x: 0.6, y: 1.7, w: 5.95, h: 4.9, fill: { color: LIGHT }, rectRadius: 0.08, line: { type: "none" } });
s.addText("LPPLS log-periodic fit (Sornette)", { x: 0.9, y: 1.9, w: 5.4, h: 0.45, fontFace: F, fontSize: 16, bold: true, color: INK, isTextBox: true, margin: 0 });
s.addText([
  { text: "On 7 Sep data: 12 of 15 windows put t⁣c between 25 Sep and 15 Oct.\n\n", options: {} },
  { text: "Window-end test, run now on the 7 Sep data: drop the last 0 / 5 / 10 / 20 days → t⁣c = 1 / 14 / 7 / 12 October, m 0.55–0.60, ω = 7. Stable.\n\n", options: { bold: true } },
  { text: "The index peaked on 6 October.\n\n", options: { bold: true, fontSize: 16, color: EMBER } },
  { text: "Refitted today, on data that includes the drawdown, t⁣c walks (29 Dec, 22 Dec, 6 Nov…) — as it should once the regime has changed.\n\nOne realisation; a maturity diagnostic that was right once, not a forecasting record.", options: { italic: true, color: GREY } },
], { x: 0.9, y: 2.45, w: 5.4, h: 4.1, fontFace: F, fontSize: 12.5, color: INK, isTextBox: true, margin: 0, valign: "top" });
s.addShape("roundRect", { x: 6.75, y: 1.7, w: 5.95, h: 4.9, fill: { color: LIGHT }, rectRadius: 0.08, line: { type: "none" } });
s.addText("Walk-forward hazard composite", { x: 7.05, y: 1.9, w: 5.4, h: 0.45, fontFace: F, fontSize: 16, bold: true, color: INK, isTextBox: true, margin: 0 });
s.addText([
  { text: "Logistic P(15% drawdown within 63 days) on the fire-weather composite, refit quarterly since 2021, now through 13 Nov.\n\n", options: {} },
  { text: "Out-of-sample AUC 0.24 — worse than a coin.\n\n", options: { bold: true, fontSize: 16, color: EMBER } },
  { text: "The composite stood at its 51st percentile on 7 Sep and its 78th on 13 Nov: it rose during the fire, not before it.\n\nThe components said where a fire would burn and where it would not. Nothing in the composite said when. That is the division of labour between a diagnostic and a forecast.", options: {} },
], { x: 7.05, y: 2.45, w: 5.4, h: 4.1, fontFace: F, fontSize: 12.5, color: INK, isTextBox: true, margin: 0, valign: "top" });
s.addText("A dry node in a sparse forest with a mature price structure needed a spark from the refinancing layer. It got one.", { x: 0.6, y: 6.7, w: 12.1, h: 0.4, fontFace: F, fontSize: 13, italic: true, color: GREY, isTextBox: true, margin: 0 });
foot(s);

// ---------- BRIDGE: TWO FORESTS ----------
s = lightSlide("Two forests: they agree on nodes, not on edges", "Bridge test · deal graph vs. correlation graph");
s.addImage({ path: "slides_fig/fig_bridge.png", x: 0.4, y: 1.5, w: 8.6, h: 3.44 });
s.addText([
  { text: "36 pairs of listed nodes; 7 carry a disclosed flow — all 7 are Nvidia pairs, so a regression on exposure size would be identified from seven points. We report the comparison itself.\n\n", options: {} },
  { text: "linked 0.34 vs unlinked 0.32\ngap +0.01, QAP p = 0.92", options: { bold: true, fontSize: 15, color: EMBER } },
  { text: "\n(5,000 node permutations; window spans the fire)\n\n", options: { fontSize: 10, color: GREY } },
  { text: "Industry class is worth +0.08. Within the seven, bigger flows co-moved less with Nvidia, not more (rank corr. −0.43).", options: {} },
], { x: 9.15, y: 1.55, w: 3.7, h: 3.9, fontFace: F, fontSize: 12, color: INK, isTextBox: true, margin: 0, valign: "top" });
s.addShape("roundRect", { x: 0.6, y: 5.55, w: 12.1, h: 1.4, fill: { color: LIGHT }, rectRadius: 0.08, line: { type: "none" } });
s.addText([
  { text: "The three most correlated pairs have zero disclosed flow between them: ", options: {} },
  { text: "CoreWeave–Nebius 0.82 · Oracle–CoreWeave 0.62 · Oracle–Nebius 0.58", options: { bold: true, color: "7D3C98" } },
  { text: " — the thin-equity trio of the quadrant, priced as one asset on the way down. ", options: {} },
  { text: "The exposure graph and the correlation forest disagree about edges and agree about nodes: fragility is a balance-sheet property, not a link property.", options: { bold: true } },
], { x: 0.85, y: 5.7, w: 11.6, h: 1.15, fontFace: F, fontSize: 13, color: INK, isTextBox: true, margin: 0, valign: "middle" });
foot(s);

// ---------- 15 SYNTHESIS ----------
s = darkSlide();
s.addText("An equity event,\nnot a credit cascade.", { x: 0.7, y: 1.4, w: 11.9, h: 1.9, fontFace: FH, fontSize: 44, color: WHITE, bold: true, isTextBox: true, margin: 0 });
s.addText([
  { text: "Oracle equity scenarios for 2030 span ", options: { color: "CADCFC" } },
  { text: "\u221236% to +144%", options: { bold: true, color: "F9E795" } },
  { text: " per share.  Its bonds moved ", options: { color: "CADCFC" } },
  { text: "30 basis points", options: { bold: true, color: "F9E795" } },
  { text: ".  The risk lives in equity.", options: { color: "CADCFC" } },
], { x: 0.7, y: 3.5, w: 11.9, h: 0.7, fontFace: F, fontSize: 20, isTextBox: true, margin: 0 });
s.addText([
  { text: "Simulation and market prices agree: contagion halts at strong balance sheets; fragility concentrates at thin-equity intermediaries and their lenders.\n\n", options: {} },
  { text: "Then it happened. From 6 October the AI complex fell 26% through the funding channel: neoclouds \u221243%, hyperscalers \u22125%, Nvidia \u221233% in equity and +6 bp in credit, and the forest never percolated. The exception remains the one to watch: if the commitment stack crystallises, the cascade reaches the hub, through the guarantee Nvidia wrote voluntarily.", options: { bold: true } },
], { x: 0.7, y: 4.6, w: 11.9, h: 2.0, fontFace: F, fontSize: 17, color: "E5E7EB", isTextBox: true, margin: 0 });

// ---------- 16 LIMITATIONS ----------
s = lightSlide("What this analysis cannot claim", "Limitations");
const lims = [
  ["14 nodes, 35 edges", "An illustrative sensitivity map, not a forecast. 54% of edges remain flagged estimates; every number inherits that."],
  ["Five treated issuers", "The permutation test is exact but low-powered: a true 10bp circularity premium could not be rejected."],
  ["Two overlapping event windows", "One episode observed twice, not independent replications. Pre-2026 bond data (DeepSeek, deal announcements) is the fix in progress."],
  ["Timing claims are diagnostics", "LPPLS awaits the window-end test; the hazard composite has no out-of-sample skill (AUC 0.28). Nvidia equity moves the crystallisation boundary and the guarantee-draw rate decides the default scenario \u2014 reported as a sensitivity table."],
];
lims.forEach((r, i) => {
  const x = 0.6 + (i % 2) * 6.25, y = 1.9 + Math.floor(i / 2) * 2.45;
  s.addShape("roundRect", { x: x, y: y, w: 5.9, h: 2.15, fill: { color: LIGHT }, rectRadius: 0.08, line: { type: "none" } });
  s.addText(r[0], { x: x + 0.35, y: y + 0.22, w: 5.2, h: 0.45, fontFace: F, fontSize: 16, bold: true, color: EMBER, isTextBox: true, margin: 0 });
  s.addText(r[1], { x: x + 0.35, y: y + 0.72, w: 5.25, h: 1.3, fontFace: F, fontSize: 13, color: INK, isTextBox: true, margin: 0 });
});
foot(s);

// ---------- 17 CLOSE ----------
s = darkSlide();
s.addText("The network is not the danger.\nThe leverage at two nodes is \u2014\nand one guarantee connects them to the hub.", { x: 0.7, y: 2.3, w: 11.9, h: 2.6, fontFace: FH, fontSize: 34, color: WHITE, bold: true, isTextBox: true, margin: 0 });
s.addText("Boyan Davidov \u00b7 davidovboyan@gmail.com \u00b7 code & data: github.com/davidovg", { x: 0.7, y: 5.6, w: 11.9, h: 0.5, fontFace: F, fontSize: 14, color: "9AA5B1", isTextBox: true, margin: 0 });
s.addText("Methods: Battiston et al. (2012) DebtRank \u00b7 Erd\u0151s\u2013R\u00e9nyi\u2013Bollob\u00e1s percolation \u00b7 Todorov (2020, JFE) DD design \u00b7 CGM (2011) clustering", { x: 0.7, y: 6.25, w: 11.9, h: 0.45, fontFace: F, fontSize: 11, color: "6B7280", isTextBox: true, margin: 0 });

P.writeFile({ fileName: "vsim_ai_capital_stack.pptx" }).then(() => console.log("deck written"));
