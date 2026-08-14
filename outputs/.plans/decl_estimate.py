import re

path = "writing/TCD_SCSS_Dissertation_Official/tcdthesis.sty"
lines = open(path, encoding="utf-8", errors="replace").read().split("\n")

start = next(i for i, l in enumerate(lines)
             if "thesisdeclarationpage" in l and "newcommand" in l)
end = start
for i in range(start, len(lines)):
    if "newpage}}" in lines[i]:
        end = i
        break

b = "\n".join(lines[start:end + 1])

# URLs render at roughly their literal length
b2 = re.sub(r"\\url\{([^}]*)\}", lambda m: "X" * len(m.group(1)), b)
# strip control sequences and braces
b2 = re.sub(r"\\[a-zA-Z]+\*?", "", b2)
b2 = re.sub(r"[{}\\]", "", b2)
# drop comment lines
b2 = "\n".join(l for l in b2.split("\n") if not l.strip().startswith("%"))
txt = re.sub(r"\s+", " ", b2).strip()

print("declaration macro at .sty lines %d-%d" % (start + 1, end + 1))
print("rendered body chars ~", len(txt))

# Parse the ACTUAL spacing factor and vspaces from the macro body, so this
# estimate responds to edits instead of reporting hardcoded values.
m_sp = re.search(r"\\begin\{spacing\}\{([0-9.]+)\}", b)
spacing = float(m_sp.group(1)) if m_sp else 1.0

vspaces_mm = []
for v in re.findall(r"\\vspace\{([0-9.]+)mm\}", b):
    vspaces_mm.append(float(v))

CHARS_PER_LINE = 72          # A4 12pt, ~441pt measure
est_lines = len(txt) / CHARS_PER_LINE
leading = 12 * 1.2 * spacing  # 12pt font, 1.2 baselineskip, parsed spacing
body_pt = est_lines * leading

vspace_pt = sum(vspaces_mm) * 2.845
print("parsed spacing factor :", spacing)
print("parsed vspaces (mm)   :", vspaces_mm)

heading_pt = 75              # \section*{Declaration} + surrounding space
sig_pt = 90                  # \thesissigline block + date

total = body_pt + vspace_pt + heading_pt + sig_pt

print("est text lines        :", round(est_lines, 1))
print("leading pt/line       :", round(leading, 2))
print("body                pt:", round(body_pt))
print("vspace  (%g mm)     pt: %d" % (sum(vspaces_mm), round(vspace_pt)))
print("heading             pt:", heading_pt)
print("signature block     pt:", sig_pt)
print("TOTAL               pt:", round(total))
print("A4 default \\textheight ~592pt (override COMMENTED at .sty:216)")
print("VERDICT:", "OVERFLOW -> spills to page 2" if total > 592 else "fits on one page")
print("overflow margin     pt:", round(total - 592))
