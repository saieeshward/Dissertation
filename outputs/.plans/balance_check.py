import re
import sys

files = [
    "writing/TCD_SCSS_Dissertation_Official/tcdthesis.sty",
    "writing/TCD_SCSS_Dissertation_Official/evaluation/evaluation.tex",
    "writing/TCD_SCSS_Dissertation_Official/conclusion/conclusion.tex",
    "writing/TCD_SCSS_Dissertation_Official/abstract/abstract.tex",
]

ok = True
for p in files:
    raw = open(p, encoding="utf-8", errors="replace").read()
    # strip comments (a % not preceded by a backslash)
    s = re.sub(r"(?<!\\)%.*", "", raw)
    # ignore escaped braces
    s_nb = re.sub(r"\\[{}]", "", s)
    o = s_nb.count("{")
    c = s_nb.count("}")

    envs = {}
    for kind, name in re.findall(r"\\(begin|end)\{([^}]+)\}", s):
        envs[name] = envs.get(name, 0) + (1 if kind == "begin" else -1)
    bad = {k: v for k, v in envs.items() if v != 0}

    status = "OK" if (o == c and not bad) else "MISMATCH"
    if status != "OK":
        ok = False
    print("%-56s braces %4d/%4d  envs %-22s %s"
          % (p.split("/")[-1], o, c, "balanced" if not bad else str(bad), status))

print("\nOVERALL:", "PASS" if ok else "FAIL")
sys.exit(0 if ok else 1)
