"""Build the round-2 review input: the Oxford prompt followed by the document with the author removed."""
import re
from pathlib import Path

here = Path(__file__).resolve().parent
tex = (here.parent / "visualizing_3d_ks.tex").read_text(encoding="utf-8")
table = (here.parent.parent / "idea" / "forcing_table.tex").read_text(encoding="utf-8")
prompt = (here / "oxford_prompt.txt").read_text(encoding="utf-8")

tex = "\n".join(line for line in tex.splitlines() if not line.startswith("\\author"))
tex = tex.replace("M.~Kernaghan", "[Author]")
tex = re.sub(r"github\.com/[A-Za-z0-9_-]+/contextuality", "[public repository]", tex)
bundle = tex + "\n\n% ---- contents of forcing_table.tex (input in Section 5) ----\n" + table

for banned in ("Kernaghan", "michaelkernaghan"):
    if banned in bundle:
        raise SystemExit(f"REFUSING: '{banned}' is still in the bundle")
if "Conjecture" not in bundle or "m(61)" not in bundle:
    raise SystemExit("REFUSING: control text missing, wrong document?")

(here / "review_bundle_round2.tex").write_text(bundle, encoding="utf-8", newline="\n")
(here / "round2_input.txt").write_text(
    prompt + "\n\n===== DOCUMENT BEGINS =====\n\n" + bundle + "\n\n===== DOCUMENT ENDS =====\n",
    encoding="utf-8",
    newline="\n",
)
print("bundle chars:", len(bundle))
