"""
tex2model.py — parse paper_vsim.tex (+ refs.bib) into a JSON document model
for the VSIM .docx builder. Handles the LaTeX subset the paper uses.
"""
import re, json, sys, os

TEX, BIB, OUT = "paper_vsim.tex", "refs.bib", "paper_model.json"

# --------------------------------------------------------------------------- #
# bibliography
# --------------------------------------------------------------------------- #
DOI = {
    "todorov2020quantify": "10.1016/j.jfineco.2019.08.003",
    "battiston2012debtrank": "10.1038/srep00541",
    "cameron2011robust": "10.1198/jbes.2010.07136",
    "diebold2014network": "10.1016/j.jeconom.2014.04.012",
    "molloy1995critical": "10.1002/rsa.3240060204",
    "bharath2008forecasting": "10.1093/rfs/hhn044",
    "johansen2000crashes": "10.1142/S0219024900000115",
    "filimonov2013stable": "10.1016/j.physa.2013.04.012",
    "krishnamurthy2011effects": "10.1353/eca.2011.0019",
    "bollobas2001random": "10.1017/CBO9780511814068",
}
def detex(s):
    s = s.replace("{\\i}", "ı").replace("\\'e", "é").replace("\\'a", "á").replace("\\H{o}", "ő").replace("\\'{e}", "é")
    s = s.replace("\\&", "&").replace("--", "-").replace("{", "").replace("}", "").replace("\\", "")
    return s.strip()

def parse_bib(path):
    txt = open(path, encoding="utf8").read()
    entries = {}
    for chunk in txt.split("@")[1:]:
        m = re.match(r"(\w+)\{(\w+),", chunk)
        if not m: continue
        kind, key = m.group(1), m.group(2); body = chunk[m.end():]
        f = {}
        for fm in re.finditer(r"(\w+)\s*=\s*\{", body):
            val, _ = brace_arg(body, fm.end() - 1)
            f[fm.group(1)] = detex(" ".join(val.split()))
        authors = [a.strip() for a in f.get("author", "").split(" and ")]
        surn = []
        for a in authors:
            if "," in a:
                last, first = [x.strip() for x in a.split(",", 1)]
            else:
                parts = a.split(); last, first = parts[-1], " ".join(parts[:-1])
            ini = " ".join(p[0] + "." for p in re.split(r"[\s\-]+", first) if p)
            surn.append((last, ini))
        entries[key] = dict(kind=kind, fields=f, surn=surn, year=f.get("year", ""))
    return entries

def intext(e, paren):
    s = e["surn"]
    if len(s) == 1: a = s[0][0]
    elif len(s) == 2: a = f"{s[0][0]} and {s[1][0]}"
    else: a = f"{s[0][0]} et al."
    return f"{a}, {e['year']}" if paren else f"{a} ({e['year']})"

def harvard(key, e):
    f, s = e["fields"], e["surn"]
    names = ", ".join(f"{l}, {i}" for l, i in s[:-1]) + (" and " if len(s) > 1 else "") + f"{s[-1][0]}, {s[-1][1]}"
    y = e["year"]; t = f.get("title", "")
    k = e["kind"].lower()
    if k == "article":
        ref = f"{names}, {y}. {t}. {f.get('journal','')}"
        if f.get("volume"): ref += f", {f['volume']}" + (f"({f['number']})" if f.get("number") else "")
        if f.get("pages"): pg = f['pages'].replace('--', '-'); ref += (", pp. " if "-" in pg else ", p. ") + pg
        ref += "."
    elif k == "book":
        ref = f"{names}, {y}. {t}."
        if f.get("edition"): ref += f" {f['edition']} ed."
        ref += f" {f.get('address','') + ': ' if f.get('address') else ''}{f.get('publisher','')}."
    else:
        ref = f"{names}, {y}. {t}. {f.get('note','Working paper')}."
    if key in DOI: ref += f" DOI: https://doi.org/{DOI[key]}"
    return ref

# --------------------------------------------------------------------------- #
# math -> unicode runs
# --------------------------------------------------------------------------- #
GREEK = {"kappa": "κ", "beta": "β", "rho": "ρ", "omega": "ω", "lambda": "λ", "alpha": "α", "varepsilon": "ε", "Delta": "Δ", "mu": "μ", "sigma": "σ"}
SYM = {"times": "×", "rightarrow": "→", "approx": "≈", "ge": "≥", "le": "≤", "in": "∈", "sum": "Σ", "dagger": "†", "infty": "∞", "cdot": "·", "pm": "±"}
S0, S1, P0, P1 = "\x01", "\x02", "\x03", "\x04"     # sub / sup markers

def math_to_text(m):
    m = m.replace("\\!", "").replace("\\;", " ").replace("\\,", "").replace("\\quad", " ").replace("~", " ")
    m = m.replace("\\%", "%").replace("\\$", "$")
    m = re.sub(r"\\mathrm\{([^}]*)\}", r"\1", m)
    m = re.sub(r"\\mathcal\{([^}]*)\}", r"\1", m)
    m = re.sub(r"\\text\{([^}]*)\}", r"\1", m)
    for k, v in GREEK.items(): m = re.sub(r"\\" + k + r"(?![a-zA-Z])", v, m)
    for k, v in SYM.items(): m = re.sub(r"\\" + k + r"(?![a-zA-Z])", v, m)
    # subscripts / superscripts -> markers (rendered as real Word sub/superscript)
    m = re.sub(r"_\{([^}]*)\}|_(\w)", lambda mm: S0 + (mm.group(1) if mm.group(1) is not None else mm.group(2)) + S1, m)
    m = m.replace("^{*}", "*")   # s*, m*: a plain asterisk reads better than a superscript one
    m = re.sub(r"\^\{([^}]*)\}|\^(\w)", lambda mm: P0 + (mm.group(1) if mm.group(1) is not None else mm.group(2)) + P1, m)
    m = m.replace("---", "-").replace("--", "-").replace("{", "").replace("}", "")
    m = re.sub(r"(?<=\d)-(?=\d)", "−", m); m = re.sub(r"^-(?=[\d$])", "−", m); m = re.sub(r"(?<=[\s(])-(?=[\d$])", "−", m)
    return m.strip()

GREEK_CHARS = set("αβγδεζηθικλμνξοπρστυφχψωΓΔΘΛΠΣΦΨΩ×≈≥≤→∈∞±·≠√∂")
def math_runs(text):
    """Greek letters in Symbol (journal rule); everything else Helvetica; variables italic;
    sub/sup markers become run attributes."""
    runs, cur, key = [], "", None
    sub = sup = False
    def push():
        nonlocal cur
        if cur: runs.append({"text": cur, "font": key[0], "i": key[3], "sub": key[1], "sup": key[2]})
        cur = ""
    for ch in text:
        if ch in (S0, S1, P0, P1):
            push(); sub = (ch == S0); sup = (ch == P0); key = None; continue
        k = ("Symbol" if ch in GREEK_CHARS else "Helvetica", sub, sup, bool(re.match(r"[A-Za-z]", ch)))   # letters italic, the rest upright
        if key is None or k == key: cur += ch; key = k
        else: push(); cur, key = ch, k
    push()
    for r in runs: r["i"] = key_italic(r)
    return runs
def key_italic(r): return r["font"] == "Helvetica" and bool(re.search(r"[A-Za-z]", r["text"]))

# --------------------------------------------------------------------------- #
# inline LaTeX -> runs
# --------------------------------------------------------------------------- #
def brace_arg(s, i):
    """s[i] == '{' -> (content, index after closing brace)"""
    assert s[i] == "{", s[i:i+20]
    depth, j = 0, i
    while j < len(s):
        if s[j] == "{": depth += 1
        elif s[j] == "}":
            depth -= 1
            if depth == 0: return s[i+1:j], j + 1
        j += 1
    raise ValueError("unbalanced")

class Ctx:
    def __init__(s, bib): s.bib = bib; s.labels = {}; s.footnotes = []; s.missing = set()

def text_clean(t):
    t = t.replace("\\%", "%").replace("\\$", "$").replace("\\&", "&").replace("\\_", "_").replace("\\#", "#")
    t = t.replace("---", "-").replace("--", "-").replace("``", "“").replace("''", "”").replace("`", "‘").replace("'", "’")
    t = t.replace("~", "\u00a0").replace("\\,", "\u202f").replace("\\ ", " ").replace("\\noindent", "")
    t = re.sub(r"\s*\n\s*", " ", t)
    return t

def inline(s, ctx, italic=False, bold=False):
    runs = []; i = 0; buf = ""
    def flush():
        nonlocal buf
        if buf: runs.append({"text": text_clean(buf), "i": italic, "b": bold, "font": "Helvetica"}); buf = ""
    while i < len(s):
        ch = s[i]
        if ch == "$":
            mm = re.compile(r"(?<!\\)\$").search(s, i + 1); j = mm.start(); flush()
            # inline mathematics as ordinary text runs (Helvetica, letters italic, digits upright, Greek in Symbol);
            # only the numbered display equations are Word equation objects
            for r in math_runs(math_to_text(s[i+1:j]).replace("-", "−")):
                r["i"] = bool(re.search(r"[A-Za-z]", r["text"])) and r["font"] == "Helvetica"
                runs.append(r)
            i = j + 1; continue
        if ch == "\\":
            m = re.match(r"\\([a-zA-Z]+)\*?", s[i:])
            if not m: buf += s[i+1] if i + 1 < len(s) and s[i+1] in "%$&_#{} " else "\\"; i += 2 if i + 1 < len(s) and s[i+1] in "%$&_#{} " else 1; continue
            cmd = m.group(1); i += m.end()
            if cmd in ("emph", "textit"):
                arg, i = brace_arg(s, i); flush(); runs += inline(arg, ctx, italic=not italic, bold=bold)
            elif cmd == "textbf":
                arg, i = brace_arg(s, i); flush(); runs += inline(arg, ctx, italic=italic, bold=True)
            elif cmd in ("citet", "citep"):
                arg, i = brace_arg(s, i); keys = [k.strip() for k in arg.split(",")]; flush()
                parts = []
                for k in keys:
                    if k in ctx.bib: parts.append(intext(ctx.bib[k], paren=(cmd == "citep")))
                    else: ctx.missing.add(k); parts.append(k)
                txt = "(" + "; ".join(parts) + ")" if cmd == "citep" else "; ".join(parts)
                runs.append({"text": txt, "i": italic, "b": bold, "font": "Helvetica"})
            elif cmd == "ref":
                arg, i = brace_arg(s, i); flush()
                runs.append({"text": ctx.labels.get(arg, "??"), "i": italic, "b": bold, "font": "Helvetica"})
            elif cmd == "label":
                arg, i = brace_arg(s, i)
            elif cmd == "footnote":
                arg, i = brace_arg(s, i); flush()
                ctx.footnotes.append(inline(arg, ctx)); runs.append({"fn": len(ctx.footnotes)})
            elif cmd in ("small", "footnotesize", "centering", "noindent", "vspace", "thanks"):
                if cmd in ("vspace", "thanks"):
                    arg, i = brace_arg(s, i)
            elif cmd == "url":
                arg, i = brace_arg(s, i); flush(); runs.append({"text": arg, "i": italic, "b": bold, "font": "Helvetica"})
            else:
                buf += "\\" + cmd
            continue
        buf += ch; i += 1
    flush()
    return [r for r in runs if r.get("fn") or r.get("text") or r.get("math")]

# --------------------------------------------------------------------------- #
# block parsing
# --------------------------------------------------------------------------- #
def parse_table(env, ctx, num):
    cap = re.search(r"\\caption\{", env); caption, _ = brace_arg(env, cap.end() - 1)
    tab = env[env.index("\\begin{tabular}"):env.index("\\end{tabular}")]
    tab = tab[tab.index("}", tab.index("\\begin{tabular}") + 15) + 1:]       # drop column spec
    head = tab.split("\\midrule")[0] if "\\midrule" in tab else ""
    n_head = len([r for r in re.split(r"\\\\", re.sub(r"\\(toprule|cmidrule(\([^)]*\))?\{[^}]*\})", "", head)) if r.strip()])
    tab = re.sub(r"\\(toprule|midrule|bottomrule)", "", tab)
    tab = re.sub(r"\\cmidrule(\([^)]*\))?\{[^}]*\}", "", tab)
    rows, notes = [], None
    for raw in [r for r in re.split(r"\\\\", tab) if r.strip()]:
        cells = []; parts = []; depth = 0; cur = ""
        for ch in raw:
            if ch == "{": depth += 1
            if ch == "}": depth -= 1
            if ch == "&" and depth == 0: parts.append(cur); cur = ""
            else: cur += ch
        parts.append(cur)
        for p in parts:
            p = p.strip(); span = 1; align = None
            if p.startswith("\\multicolumn"):
                a1, k = brace_arg(p, len("\\multicolumn")); a2, k = brace_arg(p, k); body, _ = brace_arg(p, k)
                span = int(a1); align = "c" if a2.strip().startswith("c") else "l"; p = body
                if a2.strip().startswith("p"): notes = inline(p, ctx); continue
            cells.append({"runs": inline(p, ctx), "span": span, "align": align})
        if cells: rows.append(cells)
    return {"t": "table", "num": num, "caption": inline(caption, ctx), "rows": rows, "notes": notes, "n_head": n_head}

def parse_figure(env, ctx, num):
    path = re.search(r"\\includegraphics(\[[^\]]*\])?\{([^}]*)\}", env).group(2)
    cap = re.search(r"\\caption\{", env); caption, _ = brace_arg(env, cap.end() - 1)
    return {"t": "fig", "num": num, "path": path, "caption": inline(caption, ctx)}

EQ_TEXT = {  # display equations, hand-set in Unicode (template allows text or MathType)
    "eq:circ": "circ(i) = Σ\x01j ∈ C\x02 F\x01ji\x02 / R\x01i\x02",
    "eq:dry":  "dry(i) = min{ 1, max{ 0, (B\x01i\x02 − OCF\x01i\x02) / B\x01i\x02 } }",
    "eq:ddd":  "Δs\x01i,t\x02 = α\x01i\x02 + λ\x01t\x02 + β\x011\x02 AI\x01i\x02 × Post\x01t\x02 + β\x012\x02 AI\x01i\x02 × Post\x01t\x02 × Circ\x01i\x02 + ε\x01i,t\x02",
}

def main():
    bib = parse_bib(BIB); ctx = Ctx(bib)
    tex = open(TEX, encoding="utf8").read()
    body = tex[tex.index("\\begin{document}") + len("\\begin{document}"):tex.index("\\bibliography{")]
    title = re.search(r"\\title\{(.*?)\\thanks", tex, re.S).group(1).replace("\\\\", " ").replace("\n", " ").strip()
    title = " ".join(title.split())
    abstract = body[body.index("\\begin{abstract}") + 16:body.index("\\end{abstract}")]
    kw = re.search(r"\\textbf\{Keywords:\}(.*?)\n\n", body, re.S).group(1)
    main_start = body.index("\\section{Introduction}")
    main = body[main_start:]

    # ---- pass 1: labels -> numbers ----
    sec = 0; sub = 0; tabn = 0; fign = 0; eqn = 0; used_eq = {}
    for m in re.finditer(r"\\section\{|\\subsection\{|\\begin\{table\}|\\begin\{figure\}|\\begin\{equation\}", main):
        kind = m.group(0); start = m.end()
        if kind == "\\section{": sec += 1; sub = 0; lab = re.search(r"\\label\{([^}]*)\}", main[start:start + 200]); ctx.labels[lab.group(1)] = str(sec) if lab else None
        elif kind == "\\subsection{":
            sub += 1; lab = re.search(r"\\label\{([^}]*)\}", main[start:start + 200])
            if lab: ctx.labels[lab.group(1)] = f"{sec}.{sub}"
        elif kind == "\\begin{table}": tabn += 1; lab = re.search(r"\\label\{([^}]*)\}", main[start:main.index("\\end{table}", start)]); ctx.labels[lab.group(1)] = str(tabn)
        elif kind == "\\begin{figure}": fign += 1; lab = re.search(r"\\label\{([^}]*)\}", main[start:main.index("\\end{figure}", start)]); ctx.labels[lab.group(1)] = str(fign)
        elif kind == "\\begin{equation}":
            eqn += 1; lab = re.search(r"\\label\{([^}]*)\}", main[start:main.index("\\end{equation}", start)])
            if lab: ctx.labels[lab.group(1)] = str(eqn); used_eq[lab.group(1)] = eqn
    # the dryness equation has no label in the source
    # ---- pass 2: blocks ----
    blocks = []; sec = 0; sub = 0; tabn = 0; fign = 0; eqn = 0; i = 0
    pat = re.compile(r"\\section\{|\\subsection\{|\\paragraph\{|\\begin\{table\}|\\begin\{figure\}|\\begin\{equation\}")
    def emit_text(chunk, lead=None):
        for para in re.split(r"\n\s*\n", chunk):
            if para.strip():
                runs = inline(para, ctx)
                if lead: runs = lead + runs; lead = None
                if runs: blocks.append({"t": "p", "runs": runs})
        return lead
    lead = None
    while True:
        m = pat.search(main, i)
        chunk = main[i:m.start()] if m else main[i:]
        lead = emit_text(chunk, lead)
        if not m: break
        kind = m.group(0); j = m.end()
        if kind == "\\section{":
            arg, j = brace_arg(main, j - 1); sec += 1; sub = 0
            blocks.append({"t": "h1", "num": f"{sec}.", "text": text_clean(arg).upper()}); lab = re.match(r"\\label\{[^}]*\}", main[j:]); j += lab.end() if lab else 0
        elif kind == "\\subsection{":
            arg, j = brace_arg(main, j - 1); sub += 1
            blocks.append({"t": "h2", "num": f"{sec}.{sub}", "text": text_clean(arg)}); lab = re.match(r"\\label\{[^}]*\}", main[j:]); j += lab.end() if lab else 0
        elif kind == "\\paragraph{":
            arg, j = brace_arg(main, j - 1); lead = [{"text": text_clean(arg) + " ", "b": True, "i": False, "font": "Helvetica"}]
        elif kind == "\\begin{table}":
            e = main.index("\\end{table}", j); tabn += 1; blocks.append(parse_table(main[j:e], ctx, tabn)); j = e + len("\\end{table}")
        elif kind == "\\begin{figure}":
            e = main.index("\\end{figure}", j); fign += 1; blocks.append(parse_figure(main[j:e], ctx, fign)); j = e + len("\\end{figure}")
        elif kind == "\\begin{equation}":
            e = main.index("\\end{equation}", j); eqn += 1; env = main[j:e]
            lab = re.search(r"\\label\{([^}]*)\}", env); key = lab.group(1) if lab else ("eq:dry" if "capex" in env else None)
            txt = EQ_TEXT.get(key) or math_to_text(re.sub(r"\\label\{[^}]*\}", "", env))
            blocks.append({"t": "eq", "num": f"({eqn})", "key": key, "math": txt, "runs": math_runs(txt)}); j = e + len("\\end{equation}")
        i = j
    # references: only cited keys, alphabetical
    cited = sorted({k for k in bib if re.search(r"\\cite[tp]\{[^}]*\b" + k + r"\b", body)}, key=lambda k: (bib[k]["surn"][0][0].lower(), bib[k]["year"]))
    refs = [harvard(k, bib[k]) for k in cited]
    model = {"title": title, "author": "Boyan Davidov", "date_line": "Version of 29 November 2026",
             "abstract": inline(abstract, ctx), "keywords": [k.strip() for k in text_clean(kw).rstrip(".").split(",")][:5],
             "jel": "G01; G32; D85; G12; C63", "blocks": blocks, "footnotes": ctx.footnotes, "references": refs,
             "header": "VANGUARD SCIENTIFIC INSTRUMENTS IN MANAGEMENT, vol. 23, no. 2, 2026, ISSN 1314-0582",
             "author_info": ["Boyan Davidov, PhD candidate in Data Science, Sofia University “St. Kliment Ohridski”, Sofia, Bulgaria.",
                             "Contact: B.Davidov@feb.uni-sofia.bg. ORCID iD: 0009-0002-9013-272X. Code and data: https://github.com/davidovg/ai-capital-percolation (Python scripts, inputs and derived results for every table and figure).",
                             "The first draft of this paper was presented at the VSIM’26 conference in Ravda in September 2026, before any turbulence in the markets; the diagnostics of Section 7.1 are reproduced as presented. Market data: Bloomberg and Refinitiv/LSEG. All errors are the author’s own."]}
    json.dump(model, open(OUT, "w"), ensure_ascii=False, indent=1)
    kinds = [b["t"] for b in blocks]
    print(f"blocks {len(blocks)}: " + ", ".join(f"{k}={kinds.count(k)}" for k in ("h1", "h2", "p", "eq", "table", "fig")))
    print("footnotes", len(ctx.footnotes), "| refs", len(refs), "| keywords", model["keywords"])
    if ctx.missing: print("MISSING bib keys:", ctx.missing)
    unresolved = [r["text"] for b in blocks if b["t"] == "p" for r in b["runs"] if r.get("text") == "??"]
    print("unresolved refs:", len(unresolved))
    stray = sorted({w for b in blocks if b["t"] == "p" for r in b["runs"] if r.get("text") for w in re.findall(r"\\[a-zA-Z]+", r["text"])})
    print("stray commands:", stray)

if __name__ == "__main__":
    main()
