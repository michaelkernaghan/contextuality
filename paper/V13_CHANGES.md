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

## Undecided (Michael's call)

- A known answer for real x in Section 6 of the nine-page note: whether to state one.
- A paragraph on complex rays: whether to add one.

## Housekeeping, not paper text

- Delete the stale `prolegomena/` folder.
- The check program is still named `ks_v12_prolegomena_checks.py`; rename it or leave it.
