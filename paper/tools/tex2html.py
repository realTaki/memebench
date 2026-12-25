#!/usr/bin/env python3
"""Generate site/papers/index.html (web version of the working draft) from paper/main.tex and paper/main.bbl."""
import html, re, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
tex = (ROOT / "paper/main.tex").read_text()
bbl = (ROOT / "paper/main.bbl").read_text()

entries = []
for m in re.finditer(r"\\bibitem\{([^}]*)\}\n(.*?)(?=\n\\bibitem|\n\\end\{thebibliography\})", bbl, re.S):
    entries.append((m.group(1), " ".join(m.group(2).split())))
bibnum = {k: i + 1 for i, (k, _) in enumerate(entries)}

def bib_html(s):
    s = s.replace("~", " ")
    s = re.sub(r"\\emph\{([^{}]*)\}", lambda m: "\x01" + m.group(1) + "\x02", s)
    s = s.replace("``", "\u201c").replace("''", "\u201d")
    s = s.replace("\\&", "&").replace("\\%", "%").replace("\\_", "_")
    # Drop spacing macros together with their glue (e.g. \hskip 1em plus 0.5em minus 0.4em\relax).
    s = re.sub(r"\\(?:hskip|hspace\*?|vskip|kern)\s*[-+]?[\d.]+\s*[a-zA-Z]*(?:\s*(?:plus|minus)\s*[-+]?[\d.]+\s*[a-zA-Z]*)*", " ", s)
    s = re.sub(r"\\[a-zA-Z]+\\*?", " ", s)
    s = s.replace("--", "–")
    s = s.replace("{", "").replace("}", "")
    s = " ".join(s.split())
    s = html.escape(s)
    s = s.replace("\x01", "<i>").replace("\x02", "</i>")
    return s

labels = {"fig:arch": "1"}
sec = sub = 0
fig = tab = 0
roman = ["", "I", "II", "III", "IV", "V", "VI", "VII", "VIII", "IX", "X"]
letters = "ABCDEFGHIJ"
cur_sec = ""
cur_sub = None
last_float = ""
for m in re.finditer(r"\\(section|subsection)\{[^}]*\}|\\label\{([^}]*)\}|\\begin\{(figure\*?|table\*?)\}", tex):
    if m.group(1) == "section":
        sec += 1; sub = 0; cur_sec = roman[sec]; cur_sub = None
    elif m.group(1) == "subsection":
        sub += 1; cur_sub = letters[sub - 1]
    elif m.group(3):
        if m.group(3).startswith("figure"): fig += 1; last_float = str(fig)
        else: tab += 1; last_float = roman[tab]
    elif m.group(2):
        k = m.group(2)
        if k.startswith("sec:"):
            labels[k] = cur_sec + ("-" + cur_sub if cur_sub else "")
        else:
            labels[k] = last_float

def column_aligns(spec):
    """Column alignments from a tabular spec, ignoring @{...}, >{...} and <{...} decorations
    (so the 'r' letters inside \raggedright are not read as right-alignment)."""
    aligns = []
    def skip_group(j):
        while j < len(spec) and spec[j] == " ": j += 1
        if j < len(spec) and spec[j] == "{":
            depth = 0
            while j < len(spec):
                if spec[j] == "{": depth += 1
                elif spec[j] == "}":
                    depth -= 1
                    if depth == 0:
                        return j + 1
                j += 1
        return j
    i = 0
    while i < len(spec):
        ch = spec[i]
        if ch in "@><!":
            i = skip_group(i + 1)
            continue
        if ch in "lcr":
            aligns.append(ch)
        elif ch in "pmbX":
            aligns.append("l")
            i = skip_group(i + 1) - 1
        i += 1
    return aligns


def math_html(s):
    s = s.strip()
    while True:
        m = re.search(r"\\frac\{([^{}]*)\}\{([^{}]*)\}", s)
        if not m: break
        s = s[:m.start()] + m.group(1) + "/" + m.group(2) + s[m.end():]
    s = re.sub(r"\\(?:mathrm|text)\{([^{}]*)\}", r"\1", s)
    def _sum(m):
        sub, sup = m.group(1) or m.group(2), m.group(3) or m.group(4)
        return "\x04sum\x04" + ("\x04sub\x04" + sub + "\x04/sub\x04" if sub else "") + ("\x04sup\x04" + sup + "\x04/sup\x04" if sup else "")
    s = re.sub(r"\\sum(?:_\{([^{}]*)\}|_(\w))?(?:\^\{([^{}]*)\}|\^(\w))?", _sum, s)
    rep = [
        ("\\qquad", "\u2003\u2003"), ("\\quad", "\u2003"), ("\\,", "\u2009"), ("\\;", "\u2009"),
        ("\\le", "\u2264"), ("\\ge", "\u2265"), ("\\in", "\u2208"), ("\\times", "\u00d7"),
        ("\\Delta", "\u0394"), ("\\Pi", "\u03a0"), ("\\{", "{"), ("\\}", "}"), ("\\%", "%"), ("\\$", "$"),
        ("{,}", ","), ("\\dots", "\u2026"), ("\\to", "\u2192"), ("\\neq", "\u2260"), ("\\textemdash", "\u2014"),
    ]
    for a, b in rep:
        s = s.replace(a, b)
    def sub_(m):
        return "<sub>" + html.escape(m.group(1) or m.group(2)) + "</sub>"
    pos = 0
    out = ""
    for m in re.finditer(r"_\{([^{}]*)\}|_(\w)", s):
        out += html.escape(s[pos:m.start()]) + sub_(m)
        pos = m.end()
    out += html.escape(s[pos:])
    out = out.replace("\\", "")
    for a, b in (("\x04sum\x04", "&sum;"), ("\x04sub\x04", "<sub>"), ("\x04/sub\x04", "</sub>"), ("\x04sup\x04", "<sup>"), ("\x04/sup\x04", "</sup>")):
        out = out.replace(a, b)
    return '<span class="math">' + out + "</span>"

def inline(s):
    s = " ".join(s.split())
    slots = []
    def slot(h):
        slots.append(h); return f"\x00{len(slots)-1}\x00"
    s = re.sub(r"(?<!\\)\$((?:\\\$|[^$])+)\$", lambda m: slot(math_html(m.group(1))), s)
    s = re.sub(r"\\texttt\{\\seqsplit\{([^{}]*)\}\}", lambda m: slot("<code>" + html.escape(m.group(1)) + "</code>"), s)
    s = re.sub(r"\\texttt\{([^{}]*)\}", lambda m: slot("<code>" + html.escape(m.group(1).replace("\\_", "_").replace("\\{", "{").replace("\\}", "}")) + "</code>"), s)
    s = re.sub(r"\\cite\{([^}]*)\}", lambda m: slot("[" + ", ".join(f'<a href="#ref-{bibnum[k.strip()]}">{bibnum[k.strip()]}</a>' for k in m.group(1).split(",")) + "]"), s)
    s = re.sub(r"\\ref\{([^}]*)\}", lambda m: labels[m.group(1)], s)
    def _texttt(m):
        inner = m.group(1).replace(r"\_", "_").replace(r"\{", "{").replace(r"\}", "}")
        return slot("<code>" + html.escape(inner) + "</code>")
    # Allow one level of escaped braces, e.g. \texttt{\{"prediction": true\}}.
    s = re.sub(r"\\texttt\{((?:\\[{}]|[^{}\\]|\\[^{}])*?)\}", _texttt, s)
    s = s.replace("\\anonshared", "\\texttt{anonymous-shared-data-v1}").replace("\\anontask", "\\texttt{anonymous-task-examples-v1}")
    s = re.sub(r"\\texttt\{([^{}]*)\}", lambda m: slot("<code>" + html.escape(m.group(1).replace("\\_", "_")) + "</code>"), s)
    s = s.replace("\\tbd", "\x03").replace("\\na", "\u2014")
    s = s.replace("\\%", "%").replace("\\&", "&").replace("\\_", "_").replace("\\$", "$").replace("\\{", "{").replace("\\}", "}")
    s = s.replace("~", "\u00a0")
    s = s.replace("``", "\u201c").replace("''", "\u201d")
    s = s.replace("---", "\u2014").replace("--", "\u2013")
    s = re.sub(r"\\emph\{([^{}]*)\}", r"<em>\1</em>", s)
    s = re.sub(r"\\textbf\{([^{}]*)\}", r"<strong>\1</strong>", s)
    s = s.replace("\\ ", " ").replace("\\,", "\u2009")
    s = html.escape(s, quote=False)
    for t in ["em", "strong"]:
        s = s.replace(f"&lt;{t}&gt;", f"<{t}>").replace(f"&lt;/{t}&gt;", f"</{t}>")
    s = s.replace("\x03", '<span class="tbd">[TBD]</span>')
    s = re.sub(r"\x00(\d+)\x00", lambda m: slots[int(m.group(1))], s)
    return s

inl = inline

title = re.search(r"\\title\{([^}]*)\}", tex).group(1)
abstract = tex.split("\\begin{abstract}")[1].split("\\end{abstract}")[0]
keywords = tex.split("\\begin{IEEEkeywords}")[1].split("\\end{IEEEkeywords}")[0]
body = tex.split("\\end{IEEEkeywords}")[1].split("\\bibliographystyle")[0]

ARCH = '''<figure class="arch" id="fig-arch">
<div class="arch-grid">
  <div class="arch-net"><span class="arch-net-label">private Docker network</span>
    <div class="arch-box arch-agent"><strong>Agent container</strong> (<code>main</code>)<br>1 vCPU / 6 GiB<br>model + harness, local <code>/work</code><br>no dataset, no host socket</div>
    <div class="arch-arrows"><span>MCP calls, decision \u2192</span><span>\u2190 signal, summaries, <code>/query</code> files</span></div>
    <div class="arch-box arch-mcp"><strong>MCP and evaluator</strong><br><code>mcp-server</code>, 2 vCPU / 8 GiB<br>cutoff filter, evidence masks<br>seals decisions, scores after stop</div>
  </div>
  <div class="arch-arrows arch-mount"><span>\u2190 read-only mount</span></div>
  <div class="arch-box arch-data"><strong>Private releases</strong><br>shared data V1<br>task examples V1<br>(+ private roster)</div>
  <div class="arch-box arch-score"><strong>Scorecard</strong><br><code>results.json</code>, <code>code_commit</code>, receipts, SHA-256</div>
  <div class="arch-arrows arch-back"><span>\u2190</span></div>
  <div class="arch-box arch-ver"><strong>Separate verifier</strong><br>1 vCPU / 1 GiB, aggregate result only<br><span class="arch-note">\u2191 after agent stops</span></div>
  <div class="arch-box arch-zs"><strong>ZeroShot</strong><br>fresh agent per case, 300 s per case</div>
  <div class="arch-box arch-md"><strong>Modeling</strong><br>one persistent agent; fit \u2264 1,800 s; live \u2264 30<em>N</em> s; history advances per signal</div>
</div>
<figcaption><strong>Fig. 1.</strong> {caption}</figcaption>
</figure>'''

out = []
toc = []
sec = sub = 0
tab = fig = 0
lines = body.split("\n")
i = 0
para = []
list_stack = []

def flush():
    global para
    if para:
        text = " ".join(para).strip()
        if text:
            cls = ' class="reading"' if text.startswith("\\emph{Reading Table") else ""
            out.append(f"<p{cls}>{inl(text)}</p>")
        para = []

while i < len(lines):
    st = lines[i].strip()
    if not st:
        flush(); i += 1; continue
    if st.startswith("\\label"):
        i += 1; continue
    m = re.match(r"\\section\{(.*)\}", st)
    if m:
        flush(); sec += 1; sub = 0
        sid = "sec-" + str(sec)
        toc.append((sid, f"{roman[sec]}. {m.group(1)}", []))
        if out: out.append("</section>")
        out.append(f'<section id="{sid}">\n<h2><span class="secno">{roman[sec]}.</span> {inl(m.group(1))}</h2>')
        i += 1; continue
    m = re.match(r"\\subsection\{(.*)\}", st)
    if m:
        flush(); sub += 1
        sid = f"sec-{sec}-{letters[sub-1].lower()}"
        toc[-1][2].append((sid, f"{letters[sub-1]}. {m.group(1)}"))
        out.append(f'<h3 id="{sid}"><span class="secno">{letters[sub-1]}.</span> {inl(m.group(1))}</h3>')
        i += 1; continue
    if st.startswith("\\begin{itemize}") or st.startswith("\\begin{enumerate}"):
        flush()
        tag = "ul" if "itemize" in st else "ol"
        out.append(f"<{tag}>"); list_stack.append(tag); i += 1; continue
    if st.startswith("\\end{itemize}") or st.startswith("\\end{enumerate}"):
        flush()
        if out[-1].startswith("<li>"): out[-1] += "</li>"
        out.append(f"</{list_stack.pop()}>"); i += 1; continue
    if st.startswith("\\item"):
        flush()
        if out[-1].startswith("<li>"): out[-1] += "</li>"
        out.append("<li>" + inl(st[5:].strip())); i += 1; continue
    if st.startswith("\\begin{table"):
        flush()
        block = []
        while not lines[i].strip().startswith("\\end{table"):
            block.append(lines[i]); i += 1
        i += 1
        b = "\n".join(block)
        cap = re.search(r"\\caption\{(.*?)\}\n", b, re.S).group(1)
        lab = re.search(r"\\label\{([^}]*)\}", b).group(1)
        tab += 1
        _after = b.split("\\begin{tabular}", 1)[1]
        _d = 0
        for _p, _ch in enumerate(_after):
            if _ch == "{": _d += 1
            elif _ch == "}":
                _d -= 1
                if _d == 0: break
        spec = _after[1:_p]
        aligns = column_aligns(spec)
        after = b.split("\\begin{tabular}", 1)[1]
        depth = 0
        for pos, ch in enumerate(after):
            if ch == "{": depth += 1
            elif ch == "}":
                depth -= 1
                if depth == 0: break
        tb = after[pos+1:].split("\\end{tabular}")[0]
        head, bodyrows, foot = [], [], []
        zone = "head"
        for r in [r.strip() for r in tb.split("\\\\")]:
            if r.startswith("\\midrule"):
                zone = "foot" if bodyrows else "body"
            r = re.sub(r"\\(?:toprule|midrule|bottomrule)", "", r).strip()
            if not r: continue
            cells = [c.strip().replace("\x01", "\\&") for c in r.replace("\\&", "\x01").split("&")]
            (head if zone == "head" else bodyrows if zone == "body" else foot).append(cells)
        h = [f'<div class="tablewrap" id="{lab.replace(":", "-")}">', "<table>", f"<caption><strong>Table {roman[tab]}.</strong> {inl(cap)}</caption>", "<thead><tr>"]
        merged_head = [" ".join(x[j] for x in head if j < len(x) and x[j]).strip() for j in range(len(aligns))]
        for c, a in zip(merged_head, aligns):
            h.append(f'<th scope="col" class="a-{a}">{inl(c)}</th>')
        h.append("</tr></thead><tbody>")
        for row in bodyrows:
            cls = ' class="ours"' if "MEMEBench" in row[0] else ""
            h.append(f"<tr{cls}>")
            for j, (c, a) in enumerate(zip(row, aligns)):
                if j == 0: h.append(f'<th scope="row" class="a-{a}">{inl(c)}</th>')
                else: h.append(f'<td class="a-{a}">{inl(c)}</td>')
            h.append("</tr>")
        h.append("</tbody>")
        if foot:
            h.append("<tfoot>")
            for row in foot:
                h.append("<tr>")
                for j, (c, a) in enumerate(zip(row, aligns)):
                    if j == 0: h.append(f'<th scope="row" class="a-{a}">{inl(c)}</th>')
                    else: h.append(f'<td class="a-{a}">{inl(c)}</td>')
                h.append("</tr>")
            h.append("</tfoot>")
        h.append("</table></div>")
        out.append("\n".join(h))
        continue
    if st.startswith("\\begin{align}"):
        flush()
        block = []
        i += 1
        while not lines[i].strip().startswith("\\end{align}"):
            block.append(lines[i]); i += 1
        i += 1
        h = ['<div class="equations">']
        n = 0
        for r in re.sub(r"\\label\{[^}]*\}", "", " ".join(block)).split("\\\\"):
            cells = [c.strip() for c in r.split("&") if c.strip()]
            if not cells: continue
            n += 1
            h.append('<div class="eqrow">' + "".join(f'<span class="eq">{math_html(c)}</span>' for c in cells) + f'<span class="eqno">({n})</span></div>')
        h.append("</div>")
        out.append("\n".join(h))
        continue
    if st.startswith("\\begin{figure"):
        flush()
        block = []
        while not lines[i].strip().startswith("\\end{figure"):
            block.append(lines[i]); i += 1
        i += 1
        b = "\n".join(block)
        inc = re.search(r"\\includegraphics(?:\[[^\]]*\])?\{([^}]*)\}", b)
        cap_m = re.search(r"\\caption\{(.*?)\}\n", b, re.S)
        lab_m = re.search(r"\\label\{([^}]*)\}", b)
        fig += 1
        if inc:
            stem = Path(inc.group(1)).stem
            fid = lab_m.group(1).replace(":", "-") if lab_m else f"fig-{fig}"
            cap_html = inl(cap_m.group(1)) if cap_m else ""
            out.append(
                f'<figure class="paper-fig" id="{fid}">'
                f'<img src="figures/{stem}.svg" alt="Figure {fig}" loading="lazy">'
                f'<figcaption><strong>Fig. {fig}.</strong> {cap_html}</figcaption>'
                f'</figure>'
            )
        continue
    if st.startswith("\\input{figures/architecture.tex}"):
        flush()
        fig += 1
        a = (ROOT / "paper/figures/architecture.tex").read_text()
        cap = re.search(r"\\caption\{(.*?)\}\n", a, re.S).group(1)
        out.append(ARCH.replace("{caption}", inl(cap)))
        i += 1; continue
    if list_stack and out and out[-1].startswith("<li>"):
        out[-1] += " " + inl(st); i += 1; continue
    para.append(st); i += 1
flush()
if out: out.append("</section>")
body_html = "\n".join(out)

toc_html = ['<nav class="toc" aria-label="Contents">', "<h2>Contents</h2>", "<ol>"]
for sid, t, subs in toc:
    toc_html.append(f'<li><a href="#{sid}">{inl(t)}</a>')
    if subs:
        toc_html.append("<ol>")
        for ssid, st_ in subs:
            toc_html.append(f'<li><a href="#{ssid}">{inl(st_)}</a></li>')
        toc_html.append("</ol>")
    toc_html.append("</li>")
toc_html.append('<li><a href="#references">References</a></li>')
toc_html.append("</ol></nav>")

refs = ['<section id="references">', "<h2>References</h2>", '<ol class="refs">']
for k, (key, txt) in enumerate(entries, 1):
    refs.append(f'<li id="ref-{k}" value="{k}">{bib_html(txt)}</li>')
refs.append("</ol></section>")

page = f'''<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <meta name="description" content="Working draft of the MEMEBench paper in IEEE COMPSAC 2027 format (double-blind), with a downloadable PDF. Result tables are placeholders pending formal runs.">
  <meta name="robots" content="noindex, nofollow, noarchive">
  <meta name="referrer" content="no-referrer">
  <meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'self'; base-uri 'none'; form-action 'none'">
  <title>Working Draft \u00b7 MEMEBench Paper \u00b7 MEMEBench</title>
  <link rel="stylesheet" href="../assets/site.css">
  <link rel="stylesheet" href="../assets/paper.css">
</head>
<body>
  <a class="skip" href="#main">Skip to content</a>
  <header class="mast column">
    <a class="brand" href="../index.html">MEMEBench</a>
    <nav aria-label="Primary"><a href="../index.html">Home</a><a href="../progress/index.html">Progress</a><a href="../papers/index.html" aria-current="page">Papers</a><a href="https://github.com/realTaki/memebench">GitHub <svg width="11" height="11" viewBox="0 0 12 12" aria-hidden="true"><path d="M2 10L10 2M2 2H10V10" stroke="currentColor" stroke-width="1.4" fill="none"/></svg></a></nav>
  </header>
  <main id="main" tabindex="-1" class="column papers paper-draft">
    <header class="title paper-head">
      <p class="status"><span class="badge">Working Draft</span> IEEE COMPSAC 2027 Format (Double-Blind) \u00b7 results pending formal runs</p>
      <h1>{html.escape(title)}</h1>
      <p class="authors">Anonymous Author(s) \u00b7 Paper under double-blind review</p>
      <p class="actions"><a class="pdf-button" href="./memebench-compsac2027-draft.pdf" download>Download PDF (Working Draft)</a> <a class="earlier" href="./draft.html">Earlier private draft (December 8)</a></p>
    </header>
    <section id="abstract" class="abstract">
      <h2>Abstract</h2>
      <p>{inl(abstract)}</p>
      <p class="keywords"><strong>Index Terms\u2014</strong>{inl(keywords)}</p>
    </section>
    {chr(10).join(toc_html)}
    {body_html}
    {chr(10).join(refs)}
    <section id="citation">
      <h2>How to cite MEMEBench</h2>
      <p class="note">The paper above is a Working Draft. Until a final version is released, cite the software revision and the dataset versions you used.</p>
      <p>Taki Wang and the MEMEBench Contributors. <cite>MEMEBench: Historical Trades and Wallet Activity.</cite> <a href="https://github.com/realTaki/memebench">Software repository</a>.</p>
      <p>Include the code revision. If you used benchmark data, also cite the exact dataset versions used. Current inputs: <a href="https://www.kaggle.com/datasets/takiwang/memebench/versions/1">shared MEMEBench V1</a> and <a href="https://www.kaggle.com/datasets/takiwang/memebench-copytrading-task/versions/1">CopyTrading examples V1</a>. <a href="https://github.com/realTaki/memebench/blob/main/CITATION.cff">Citation metadata</a></p>
    </section>
  </main>
  <footer class="column">
    <span><a href="https://orcid.org/0009-0004-6441-9203">Taki Wang</a> &amp; <a href="https://github.com/realTaki/memebench/graphs/contributors">contributors</a> \u00b7 Working Draft</span>
    <nav aria-label="Project resources">
      <a href="https://github.com/realTaki/memebench/blob/main/CONTRIBUTING.md">Contribute</a>
      <a href="https://github.com/realTaki/memebench/blob/main/CITATION.cff">Cite</a>
      <a href="#main">Top \u2191</a>
    </nav>
  </footer>
</body>
</html>
'''
(ROOT / "site/papers/index.html").write_text(page)
text_only = re.sub(r"<[^>]+>", "", page)
leftover = re.findall(r"\\[a-zA-Z]+", text_only)
print("entries", len(entries), "leftover commands", sorted(set(leftover)))
print("labels", labels)
print("dollars", text_only.count("$"))
