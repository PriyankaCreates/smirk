"""Build paper/research_note.pdf from paper/research_note.md with pandoc and pdflatex.

Pandoc writes every table as a longtable, which can break across pages and
crowd the footer next to figures. Here each one becomes an ordinary floating
table so it stays in one piece.

    python scripts/build_paper.py        (needs pandoc and a TeX Live with pdflatex)
"""
from __future__ import annotations

import re
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PAPER = ROOT / "paper"


def longtable_to_table(tex: str) -> str:
    def fix(m: re.Match) -> str:
        spec, body = m.group(1), m.group(2)
        cap = re.search(r"\\caption\{(.*?)\}\\tabularnewline", body, re.S)
        head = body.split("\\endfirsthead")[0]
        head = re.sub(r"\\caption\{.*?\}\\tabularnewline", "", head, flags=re.S)
        rows = body.split("\\endlastfoot")[-1]
        out = ["\\begin{table}[!htbp]", "\\centering\\small"]
        if cap:
            out.append(f"\\caption{{{cap.group(1)}}}")
        out += [f"\\begin{{tabular}}{{{spec}}}", head.strip(), rows.strip(), "\\bottomrule\\noalign{}",
                "\\end{tabular}", "\\end{table}"]
        return "\n".join(out)
    return re.sub(r"\\begin\{longtable\}\[\]\{(.*?)\}\n(.*?)\\end\{longtable\}", fix, tex, flags=re.S)


def main() -> None:
    tex_path = PAPER / "research_note.tex"
    subprocess.run(["pandoc", "research_note.md", "-s", "-o", tex_path.name, "--resource-path=.:.."],
                   cwd=PAPER, check=True)
    tex_path.write_text(longtable_to_table(tex_path.read_text()))
    for _ in range(2):   # second pass settles figure and table numbers
        subprocess.run(["pdflatex", "-interaction=nonstopmode", "-halt-on-error", tex_path.name],
                       cwd=PAPER, check=True, stdout=subprocess.DEVNULL)
    for ext in (".aux", ".log", ".out", ".tex"):
        (PAPER / f"research_note{ext}").unlink(missing_ok=True)
    print("built paper/research_note.pdf")


if __name__ == "__main__":
    main()
