# Changes to make in v13

v12 is parked as it stands (commits `3f1bd3d`, `08a3c90`, `f44dc17`). Nothing in this list has
been applied to it. Add an item here when a change is found; apply them together when v13 is
opened.

Started 2026-12-12. Each item says where it came from.

## Open

1. **Section 0, the omitted case.** `v12_s0` near line 93 lists when a pair of coordinate
   triples is orthogonal and leaves out the case "zero for no x". Source: Section 0 review
   finding, recorded 2026-12-06, not applied anywhere.
2. **"Positions" against "coordinate values".** v12 counts a rung by coordinate values in the
   old way. The two short notes count *positions* (a pair of lines at plus and minus v counted
   once) and use "coordinate values" for the numbers themselves (0, plus and minus 1, plus and
   minus x). v13 should take the notes' usage throughout. Source: vocabulary rulings of
   2026-12-06.
3. **The lower bound 25.** The wording for the real lower bound 25 (Li and Ganesh,
   arXiv:2611.35799) went into v12 on 2026-12-06. The bibitem title was not re-checked against
   the arXiv listing. Check it before v13 is released.
4. **Credit for the cube drawing.** State it as in the notes: the idea was given to Peres by
   Penrose (Peres's letter of 16 February 1996, Appendix F of arXiv:2501.11640v1). Michael is to
   read Appendix F himself before any release.
5. **Pointers to the two notes.** v13's introduction should send the reader to
   `brief/ks_cube_brief.pdf` (three pages) and `visualizing/visualizing_3d_ks.pdf` (nine pages)
   for the point of view, and can then shorten its own account of it.
6. **The reported complex lower bound 25.** Bu, Wu and Xu, "Complete Proof of the Peres
   Conjecture for Contextuality", arXiv:2612.27917v1 (17 December 2026), Theorem 1, report that
   every KS set in complex dimension three has at least 25 rays. If adopted, the complex gap
   reads 25 to 31 and the case x = 1+i reads 25 to 45. Word it as *reported*, not proved: the
   search archive for this bound is available on request only, and nothing is machine-checked.
   Suggested sentence: "Li, Bright and Ganesh established the complex lower bound 24; Bu, Wu and
   Xu report an improvement to 25 by exhaustive enumeration with exact geometric exclusions (the
   full search archive is available on request)." For x = 1+i: "between 24 and 45, or 25 and 45
   on the reported bound of Bu, Wu and Xu." Add a bibitem and check its title against the arXiv
   listing. Places that state 24 today: `v12_s1_intro.tex:16`, `v12_s4_conj.tex:78`,
   `v12_s7_open.tex:13`; outside the paper, `idea/cube_idea.tex:303` and `:343`,
   `visualizing/visualizing_3d_ks.tex:297`, `brief/ks_cube_brief.tex:284` (the brief also gives
   the open sizes as 24 to 30). Source: paper read in full 2026-12-21; GPT review at
   `claude-inbox/peer-reviews/codex-review-20261221-145715.txt`.
7. **Four-dimensional minimum, source of the bound.** The same paper's introduction gives the
   chain for 18 being minimal in dimension four: Xu, Chen and Guehne, Phys. Rev. Lett. 124,
   230401 (2020), resting on Pavicic et al., J. Phys. A 38, 1577 (2005) for real rays; the
   complex case was open until Bu, Wu and Xu. Taken from their introduction, not checked against
   the 2020 paper. Use where v13 or the notes mention the 18-ray set.

## Undecided (Michael's call)

- A known answer for real x in Section 6 of the nine-page note: whether to state one.
- A paragraph on complex rays: whether to add one.
- Whether to adopt the reported complex bound 25 at all (item 6), or state 24 and mention 25
  as reported.
- Whether the parked "no 30-ray set" attempt takes up Bu, Wu and Xu's structural conditions.
  Their Lemma 5 is stated for at most 24 rays but its proof does not use that: any
  vertex-minimal KS set in complex dimension three has minimum degree at least 3, no
  four-cycle, and maximum degree between 4 and floor((n-1)/2), so at most 14 at n = 30. The
  attempt must start from a smallest counterexample, since a 30-ray set need not be minimal.

## Housekeeping, not paper text

- Delete the stale `prolegomena/` folder.
- The check program is still named `ks_v12_prolegomena_checks.py`; rename it or leave it.
