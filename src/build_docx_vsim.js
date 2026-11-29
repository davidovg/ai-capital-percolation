// build_docx_vsim.js — VSIM journal format (Helvetica, A4, 2 cm margins, 12 pt / 1.2 lines)
const fs = require("fs");
const sizeOf = (p) => { const b = fs.readFileSync(p); return { w: b.readUInt32BE(16), h: b.readUInt32BE(20) }; };
const { SymbolRun, Math: DMath, MathRun, MathFraction, MathSubScript, MathSuperScript, MathSubSuperScript, MathSum,
  Document, Packer, Paragraph, TextRun, Tab, TabStopType, TabStopPosition, AlignmentType, Header,
  Table, TableRow, TableCell, WidthType, BorderStyle, ImageRun, FootnoteReferenceRun, LineRuleType,
} = require("docx");

const M = JSON.parse(fs.readFileSync("paper_model.json", "utf8"));
const HELV = "Helvetica", SYMB = "Symbol";
const SYMCODE = { "α":"61","β":"62","γ":"67","δ":"64","ε":"65","ζ":"7A","η":"68","θ":"71","ι":"69","κ":"6B","λ":"6C","μ":"6D","ν":"6E","ξ":"78","ο":"6F","π":"70","ρ":"72","σ":"73","τ":"74","υ":"75","φ":"66","χ":"63","ψ":"79","ω":"77",
  "Γ":"47","Δ":"44","Θ":"51","Λ":"4C","Π":"50","Σ":"53","Φ":"46","Ψ":"59","Ω":"57",
  "×":"B4","≈":"BB","≥":"B3","≤":"A3","→":"AE","∈":"CE","∞":"A5","±":"B1","·":"D7","−":"2D","≠":"B9","√":"D6","∂":"B6" };
const PT = (p) => p * 2;                       // half-points
const CM = (c) => Math.round(c * 567);         // twips
const BODY = { before: 60, after: 0, line: 288, lineRule: LineRuleType.AUTO };   // 3 pt before, 1.2 lines
const SINGLE = { before: 0, after: 0, line: 240, lineRule: LineRuleType.AUTO };
const TEXT_W = CM(17);                         // A4 minus 2 cm margins

// ---------- runs ----------

// ---- Word equation objects (OMML) from the converter's marker strings ----
const S0 = "\u0001", S1 = "\u0002", P0 = "\u0003", P1 = "\u0004";
function mathChildren(str) {
  const slash = str.indexOf("/");   // a top-level slash after "=" becomes a proper fraction
  const lhsEq = slash > 0 ? str.lastIndexOf("=", slash) : -1;
  if (slash > 0 && !str.slice(lhsEq + 1).includes("(")) {
    const head = lhsEq >= 0 ? str.slice(0, lhsEq + 1) : "";
    const num = str.slice(head.length, slash).trim(), den = str.slice(slash + 1).trim();
    return [...(head ? mathChildren(head) : []), new MathFraction({ numerator: mathChildren(num), denominator: mathChildren(den) })];
  }
  const out = []; let cur = "";
  const flush = () => {
    if (!cur) return;
    // multi-letter names in upright text; "*", "|", "<", ">" and brackets as literal (normal-text) characters so that
    // LibreOffice's formula importer does not read them as operators
    for (const piece of cur.split(/([A-Za-z]{2,}|[*|<>\[\]]+)/)) {
      if (!piece) continue;
      out.push(NORMAL.has(piece) || /^[*|<>\[\]]+$/.test(piece) ? nr(piece) : mr(piece));
    }
    cur = "";
  };
  const atom = () => {  // detach the trailing symbol that carries the script
    const mm = cur.match(/([A-Za-z]+|[^\s]+?)$/); if (!mm) return "";
    const base = mm[1]; cur = cur.slice(0, cur.length - base.length); return base;
  };
  let i = 0;
  while (i < str.length) {
    const ch = str[i];
    if (ch === S0 || ch === P0) {
      const end = ch === S0 ? S1 : P1; const j = str.indexOf(end, i + 1); const script = str.slice(i + 1, j);
      const base = atom(); flush(); const baseRun = NORMAL.has(base) ? nr(base) : mr(base);
      let k = j + 1;
      if (ch === S0 && str[k] === P0) {  // subscript immediately followed by superscript
        const j2 = str.indexOf(P1, k + 1); const sup = str.slice(k + 1, j2); k = j2 + 1;
        out.push(new MathSubSuperScript({ children: [baseRun], subScript: mathChildren(script), superScript: mathChildren(sup) }));
      } else if (ch === S0) out.push(new MathSubScript({ children: [baseRun], subScript: mathChildren(script) }));
      else out.push(new MathSuperScript({ children: [baseRun], superScript: mathChildren(script) }));
      i = k; continue;
    }
    cur += ch; i++;
  }
  flush(); return out;
}
const mr = t => new MathRun(t), nr = t => new MathRun("NOR:" + t), sub = (b, s) => new MathSubScript({ children: [mr(b)], subScript: [mr(s)] });
const NORMAL = new Set(["AI", "Post", "Circ", "OCF", "vul", "min", "max", "dry", "circ", "capex", "fixed", "charges"]);
const nsub = (b, s) => new MathSubScript({ children: [nr(b)], subScript: [mr(s)] });
const DISPLAY = {
  "eq:circ": () => [new MathFraction({ numerator: [new MathSum({ children: [sub("F", "ji")], subScript: [mr("j ∈ "), sub("C", "i")] })], denominator: [sub("R", "i")] })],
  "eq:dry":  () => [nr("dry"), mr("(i) = "), nr("min"), mr("{1, "), nr("max"), mr("{0, "), new MathFraction({ numerator: [sub("B", "i"), mr(" − "), nsub("OCF", "i")], denominator: [sub("B", "i")] }), mr("}}")],
  "eq:ddd":  () => [mr("Δ"), sub("s", "i,t"), mr(" = "), sub("α", "i"), mr(" + "), sub("λ", "t"), mr(" + "), sub("β", "1"), mr(" "), nsub("AI", "i"), mr(" × "), nsub("Post", "t"),
                    mr(" + "), sub("β", "2"), mr(" "), nsub("AI", "i"), mr(" × "), nsub("Post", "t"), mr(" × "), nsub("Circ", "i"), mr(" + "), sub("ε", "i,t")],
};

function runs(list, base = {}) {
  const out = [];
  for (const r of list) {
    if (r.fn) { out.push(new FootnoteReferenceRun(r.fn)); continue; }
    if (r.math !== undefined) { out.push(new DMath({ children: mathChildren(r.math) })); continue; }
    const props = { italics: !!(r.i ^ (base.italics || false)), bold: !!(r.b || base.bold), size: base.size || PT(12), subScript: !!r.sub, superScript: !!r.sup };
    if (r.font === "Symbol") {   // Greek letters and operators: real Symbol-font characters (w:sym), which Word and LibreOffice both render
      for (const ch of r.text) {
        const code = SYMCODE[ch];
        if (code) out.push(new SymbolRun({ char: "F0" + code, symbolfont: SYMB, ...props }));
        else out.push(new TextRun({ text: ch, font: HELV, ...props }));
      }
      continue;
    }
    // the journal's Helvetica.ttf carries Cyrillic outlines in the accented-Latin slots (á -> б), so accented letters go in Arial
    for (const piece of r.text.split(/([\u00C0-\u024F]+)/)) {
      if (!piece) continue;
      out.push(new TextRun({ text: piece, font: /[\u00C0-\u024F]/.test(piece) ? "Arial" : HELV, ...props }));
    }
  }
  return out;
}
const para = (children, opts = {}) => new Paragraph({ children, alignment: AlignmentType.JUSTIFIED, spacing: BODY, ...opts });
const empty = () => new Paragraph({ children: [new TextRun({ text: "", font: HELV, size: PT(12) })], spacing: BODY });
const src = (text, size = 10) => new Paragraph({ children: [new TextRun({ text, font: HELV, size: PT(size) })], spacing: { before: 0, after: 60, line: 240 } });

// ---------- footnotes ----------
const footnotes = {};
M.footnotes.forEach((f, i) => {
  footnotes[i + 1] = { children: [new Paragraph({ children: runs(f, { size: PT(10) }), alignment: AlignmentType.JUSTIFIED, spacing: SINGLE })] };
});

// ---------- body ----------
const body = [];
body.push(new Paragraph({ children: [new TextRun({ text: M.date_line, font: HELV, size: PT(12) })], spacing: BODY }));
body.push(new Paragraph({ children: [new TextRun({ text: M.title.toUpperCase(), font: HELV, size: PT(24), bold: true })], alignment: AlignmentType.CENTER, spacing: { before: 60, after: 0 } }));
const BLIND = process.env.BLIND === "1";
if (BLIND) {  // anonymise self-citations for blind review
  M.references = M.references.map(r => r.startsWith("Davidov, B., 2026.") ? "Author, 2026. Reference withheld for blind review." : r);
  const anon = o => { if (typeof o === "string") return o.replace(/Davidov \(2026\)/g, "Author (2026)").replace(/\(Davidov, 2026\)/g, "(Author, 2026)").replace(/Davidov/g, "Author");
                      if (Array.isArray(o)) return o.map(anon); if (o && typeof o === "object") { for (const k of Object.keys(o)) o[k] = anon(o[k]); } return o; };
  M.blocks = anon(M.blocks); M.footnotes = anon(M.footnotes);
}
body.push(new Paragraph({ children: [new TextRun({ text: `Author: ${BLIND ? "Author" : M.author}`, font: HELV, size: PT(16) })], alignment: AlignmentType.CENTER, spacing: { before: 60, after: 0 } }));
body.push(empty());
body.push(para([new TextRun({ text: "Abstract: ", font: HELV, size: PT(12), italics: true }), ...runs(M.abstract, { italics: true })], { indent: { firstLine: CM(1.25) } }));
body.push(para([new TextRun({ text: "Keywords: " + M.keywords.join("; "), font: HELV, size: PT(12), italics: true })], { indent: { firstLine: CM(1.25) } }));
body.push(empty());
body.push(para([new TextRun({ text: "JEL: " + M.jel, font: HELV, size: PT(12), italics: true })], { indent: { firstLine: CM(1.25) } }));
body.push(empty());

let tabN = 0, figN = 0;
for (const b of M.blocks) {
  if (b.t === "h1") {
    body.push(new Paragraph({ children: [new TextRun({ text: `${b.num} ${b.text}`, font: HELV, size: PT(12), bold: true })], alignment: AlignmentType.JUSTIFIED, spacing: { before: 180, after: 0, line: 288 }, keepNext: true }));
  } else if (b.t === "h2") {
    body.push(new Paragraph({ children: [new TextRun({ text: `${b.num} ${b.text}`, font: HELV, size: PT(12), bold: true })], alignment: AlignmentType.JUSTIFIED, spacing: { before: 120, after: 0, line: 288 }, keepNext: true }));
  } else if (b.t === "p") {
    body.push(para(runs(b.runs), { indent: { firstLine: CM(1.25) } }));
  } else if (b.t === "eq") {
    const none = { style: BorderStyle.NONE, size: 0, color: "FFFFFF" }, nb = { top: none, bottom: none, left: none, right: none };
    const wEq = TEXT_W - CM(1.5), wNum = CM(1.5);
    body.push(new Table({
      rows: [new TableRow({ children: [
        new TableCell({ children: [new Paragraph({ children: [...(b.key === "eq:circ" ? [new TextRun({ text: "circ(i) = ", font: HELV, size: PT(12), italics: true })] : []), new DMath({ children: DISPLAY[b.key] ? DISPLAY[b.key]() : mathChildren(b.math) })], alignment: AlignmentType.CENTER, spacing: BODY })], width: { size: wEq, type: WidthType.DXA }, borders: nb }),
        new TableCell({ children: [new Paragraph({ children: [new TextRun({ text: b.num, font: HELV, size: PT(12) })], alignment: AlignmentType.RIGHT, spacing: BODY })], width: { size: wNum, type: WidthType.DXA }, borders: nb }),
      ] })],
      width: { size: TEXT_W, type: WidthType.DXA }, columnWidths: [wEq, wNum],
    }));
  } else if (b.t === "table") {
    tabN++;
    body.push(new Paragraph({ children: [new TextRun({ text: `Tab. ${tabN}. `, font: HELV, size: PT(10), bold: true }), ...runs(b.caption, { size: PT(10) })], spacing: { before: 120, after: 60, line: 240 }, keepNext: true }));
    const ncol = Math.max(...b.rows.map(r => r.reduce((a, c) => a + c.span, 0)));
    const first = Math.round(TEXT_W * (ncol <= 5 ? 0.38 : 0.26)), rest = Math.floor((TEXT_W - first) / (ncol - 1));
    const widths = [first, ...Array(ncol - 1).fill(rest)];
    const border = { style: BorderStyle.SINGLE, size: 4, color: "000000" }, none = { style: BorderStyle.NONE, size: 0, color: "FFFFFF" };
    const tableRows = b.rows.map((cells, ri) => {
      const nHead = b.n_head || 1; const isHead = ri < nHead;
      let col = 0;
      const tcs = cells.map((c, ci) => {
        const span = c.span; const w = widths.slice(col, col + span).reduce((a, x) => a + x, 0); col += span;
        const align = c.align === "c" || (ci > 0 && ri >= nHead) ? AlignmentType.CENTER : AlignmentType.LEFT;
        return new TableCell({
          children: [new Paragraph({ children: runs(c.runs, { size: PT(10), bold: isHead }), alignment: align, spacing: SINGLE, keepNext: ri < b.rows.length - 1 })],
          width: { size: w, type: WidthType.DXA }, columnSpan: span,
          borders: { top: ri === 0 ? border : none, bottom: ri === b.rows.length - 1 ? border : (ri === nHead - 1 ? border : none), left: none, right: none },
          margins: { top: 30, bottom: 30, left: 60, right: 60 },
        });
      });
      return new TableRow({ children: tcs, cantSplit: true, tableHeader: isHead });
    });
    body.push(new Table({ rows: tableRows, width: { size: TEXT_W, type: WidthType.DXA }, columnWidths: widths }));
    body.push(new Paragraph({ children: [new TextRun({ text: "Source: own calculations. ", font: HELV, size: PT(10) }), ...(b.notes ? runs(b.notes, { size: PT(10) }) : [])], alignment: AlignmentType.JUSTIFIED, spacing: { before: 60, after: 120, line: 240 } }));
  } else if (b.t === "fig") {
    figN++;
    const dim = sizeOf(b.path); const wpx = 640; const hpx = Math.round(wpx * dim.h / dim.w);
    body.push(new Paragraph({ children: [new TextRun({ text: `Fig. ${figN}. `, font: HELV, size: PT(10), bold: true }), ...runs(b.caption, { size: PT(10) })], spacing: { before: 120, after: 60, line: 240 }, keepNext: true }));
    body.push(new Paragraph({ children: [new ImageRun({ type: "png", data: fs.readFileSync(b.path), transformation: { width: wpx, height: hpx } })], alignment: AlignmentType.CENTER, spacing: { before: 0, after: 0 } }));
    body.push(src("Source: own calculations; market data Bloomberg and Refinitiv/LSEG, company filings."));
  }
}

// ---------- references ----------
body.push(new Paragraph({ children: [new TextRun({ text: "References", font: HELV, size: PT(12), bold: true })], spacing: { before: 180, after: 0, line: 288 }, keepNext: true }));
M.references.forEach((r, i) => {
  body.push(new Paragraph({ children: runs([{ text: `${i + 1}. ${r}` }]), alignment: AlignmentType.LEFT, spacing: BODY }));
});
// ---------- author info ----------
if (!BLIND) {
body.push(new Paragraph({ children: [new TextRun({ text: "Information about the author", font: HELV, size: PT(12), bold: true })], spacing: { before: 180, after: 0, line: 288 }, keepNext: true }));
for (const t of M.author_info) body.push(new Paragraph({ children: [new TextRun({ text: t, font: HELV, size: PT(12) })], alignment: AlignmentType.JUSTIFIED, spacing: BODY }));
}

const doc = new Document({
  creator: BLIND ? "Author" : "Boyan Davidov", lastModifiedBy: BLIND ? "Author" : "Boyan Davidov", title: M.title,
  styles: { default: { document: { run: { font: HELV, size: PT(12) }, paragraph: { spacing: BODY } } } },
  footnotes,
  sections: [{
    properties: { page: { size: { width: 11906, height: 16838 }, margin: { top: CM(2), bottom: CM(2), left: CM(2), right: CM(2), header: CM(1), footer: CM(1) } } },
    headers: { default: new Header({ children: [new Paragraph({ children: [new TextRun({ text: M.header, font: HELV, size: PT(10) })], spacing: { before: 0, after: 0 } })] }) },
    children: body,
  }],
});
Packer.toBuffer(doc).then(buf => { fs.writeFileSync(BLIND ? "paper_vsim_blind.docx" : "paper_vsim.docx", buf); console.log("written paper_vsim.docx"); });
