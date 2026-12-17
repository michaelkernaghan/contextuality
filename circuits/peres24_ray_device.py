"""Peres-24 ray test (mid-circuit) on simulated copies of real IBM devices.

Same circuits as peres24_ray_test.py: one reused ancilla, each ray measured
and the ancilla reset before the next ray, barriers between rays. Here they
are compiled to a device with ONE fixed placement (two system qubits and the
ancilla on chosen physical qubits), routed, and scheduled, then simulated with
the device's frozen calibration noise.

Reported per device:
  S, T        the pair test (bound 5, ideal 6) and basis test (bound 20, ideal 24)
  compile     whether each ray compiles to ONE gate sequence in every context.
              Routing can leave SWAPs that carry across a barrier, which would
              make a ray's compiled gates depend on what came before it. This
              check can fail; a failure means the contexts are not the same
              experiment for that ray.
  repeat      A, B, A again for orthogonal rays (compatible: should agree) and
              for non-orthogonal rays (not compatible: ideal value shown)

Input state is |00> only. No IBM account is used; calibration data is a frozen
snapshot, and crosstalk is not modelled.
"""
import sys
import time
from itertools import combinations
from pathlib import Path

import numpy as np
from qiskit import QuantumCircuit
from qiskit.transpiler import generate_preset_pass_manager
from qiskit_aer import AerSimulator
from qiskit_ibm_runtime import fake_provider

sys.path.insert(0, str(Path(__file__).parent))
from peres24_bases import orthogonal_tetrads, peres_rays, unit  # noqa: E402
from peres24_ray_test import ancilla_probs, controlled_reflection, midcircuit_circuit  # noqa: E402

BACKENDS = ["FakeSherbrooke", "FakeTorino", "FakeFez"]
SHOTS = 4000
N_REPEAT = 8


def best_triple(backend) -> tuple[int, int, int]:
    """(system0, system1, ancilla) physical qubits: ancilla adjacent to both
    system qubits, lowest summed two-qubit and readout error."""
    target = backend.target
    two = next(n for n in ("cz", "ecr") if n in target.operation_names)

    def val(x):
        return 1.0 if x is None else x

    def link_error(a: int, b: int) -> float | None:
        for key in ((a, b), (b, a)):
            if key in target[two]:
                return val(target[two][key].error)
        return None

    adjacency: dict[int, set[int]] = {}
    for a, b in backend.coupling_map.get_edges():
        adjacency.setdefault(a, set()).add(b)
        adjacency.setdefault(b, set()).add(a)

    best = None
    for anc, neighbours in adjacency.items():
        for p0, p1 in combinations(sorted(neighbours), 2):
            e0, e1 = link_error(anc, p0), link_error(anc, p1)
            if e0 is None or e1 is None:
                continue
            score = e0 + e1 + sum(val(target["measure"][(q,)].error) for q in (p0, p1, anc))
            if best is None or score < best[0]:
                best = (score, (p0, p1, anc))
    return best[1]


def two_qubit_count(qc: QuantumCircuit) -> int:
    return sum(1 for inst in qc.data if inst.operation.num_qubits == 2 and inst.operation.name != "barrier")


def segments(tqc: QuantumCircuit) -> list[tuple]:
    """Gate sequence of each barrier-fenced block, physical qubits included."""
    blocks: list[list[tuple]] = [[]]
    for inst in tqc.data:
        name = inst.operation.name
        if name == "barrier":
            blocks.append([])
        elif name not in ("measure", "reset", "delay"):
            params = tuple(round(float(p), 9) for p in inst.operation.params)
            blocks[-1].append((name, params, tuple(tqc.find_bit(q).index for q in inst.qubits)))
    return [tuple(b) for b in blocks if b]


def counts_for(circuits: list[QuantumCircuit], sim: AerSimulator) -> list[dict[str, int]]:
    return sim.run(circuits, shots=SHOTS).result().get_counts()


def run_device(name: str, rays, vectors, tetrads, edges, gates) -> None:
    t0 = time.time()
    backend = getattr(fake_provider, name)()
    layout = list(best_triple(backend))
    pm = generate_preset_pass_manager(
        optimization_level=3, backend=backend, initial_layout=layout,
        seed_transpiler=0, scheduling_method="alap",
    )
    sim = AerSimulator.from_backend(backend, seed_simulator=7)
    print(f"\n{name}: system qubits {layout[0]}, {layout[1]}, ancilla {layout[2]}")

    ids = range(len(rays))
    singles_l = [midcircuit_circuit((i,), gates, None) for i in ids]
    pairs_l = [midcircuit_circuit(e, gates, None) for e in edges]
    bases_l = [midcircuit_circuit(t, gates, None) for t in tetrads]
    non_edges = [(i, j) for i, j in combinations(ids, 2) if (i, j) not in set(edges) and np.dot(rays[i], rays[j]) != 0]
    rep_edges = [edges[k] for k in np.linspace(0, len(edges) - 1, N_REPEAT, dtype=int)]
    rep_non = [non_edges[k] for k in np.linspace(0, len(non_edges) - 1, N_REPEAT, dtype=int)]
    rep_l = [midcircuit_circuit((i, j, i), gates, None) for i, j in rep_edges + rep_non]

    singles, pairs, bases, reps = (pm.run(x) for x in (singles_l, pairs_l, bases_l, rep_l))
    print(f"  compiled {len(singles) + len(pairs) + len(bases) + len(reps)} circuits in {time.time() - t0:.0f}s")

    # Compile consistency: every ray block in every pair circuit.
    forms: dict[int, set[tuple]] = {}
    bad_shape = 0
    for (i, j), tqc in zip(edges, pairs):
        blocks = segments(tqc)
        if len(blocks) != 2:
            bad_shape += 1
            continue
        forms.setdefault(i, set()).add(blocks[0])
        forms.setdefault(j, set()).add(blocks[1])
    single_forms = {i: segments(tqc)[0] for i, tqc in zip(ids, singles)}
    one_form = sum(len(v) == 1 for v in forms.values())
    matches_single = sum(forms[i] == {single_forms[i]} for i in forms)
    per_ray_2q = [sum(1 for op in single_forms[i] if len(op[2]) == 2) for i in ids]
    print(
        f"  compile: rays with ONE compiled form across all pair contexts: {one_form} of {len(forms)}"
        f"; identical to the stand-alone readout: {matches_single} of {len(forms)}"
        f"; unexpected block count in {bad_shape} circuits"
    )
    print(f"  two-qubit gates per ray readout (stand-alone): {min(per_ray_2q)} to {max(per_ray_2q)}")

    r_singles, r_pairs, r_bases, r_reps = (counts_for(x, sim) for x in (singles, pairs, bases, reps))
    p1 = [c.get("1", 0) / SHOTS for c in r_singles]
    p11 = [c.get("11", 0) / SHOTS for c in r_pairs]
    s_val = sum(p1) - sum(p11)
    s_err = np.sqrt(sum(p * (1 - p) / SHOTS for p in p1 + p11))
    means = [sum(n * (-1) ** b.count("1") for b, n in c.items()) / SHOTS for c in r_bases]
    t_val = -sum(means)
    t_err = np.sqrt(sum((1 - m * m) / SHOTS for m in means))
    print(f"  S = {s_val:.3f} +- {s_err:.3f}   (bound 5, ideal 6)   {'ABOVE' if s_val - 2 * s_err > 5 else 'not clearly above'} the bound")
    print(f"  T = {t_val:.3f} +- {t_err:.3f}   (bound 20, ideal 24)  {'ABOVE' if t_val - 2 * t_err > 20 else 'not clearly above'} the bound")

    def agree(c: dict[str, int]) -> float:
        return sum(n for b, n in c.items() if b[-1] == b[-3]) / SHOTS

    a_orth = np.mean([agree(c) for c in r_reps[:N_REPEAT]])
    a_non = np.mean([agree(c) for c in r_reps[N_REPEAT:]])
    ideal_non = np.mean([
        sum(p for idx, p in enumerate(ancilla_probs((i, j, i), gates, None)) if (idx & 1) == ((idx >> 2) & 1))
        for i, j in rep_non
    ])
    print(
        f"  repeat A,B,A: orthogonal pairs {a_orth:.3f} (ideal 1.000); "
        f"non-orthogonal {a_non:.3f} (ideal {ideal_non:.3f}), {N_REPEAT} pairs each"
    )
    print(f"  done in {time.time() - t0:.0f}s")


def main() -> None:
    rays = peres_rays()
    vectors = [unit(r) for r in rays]
    tetrads = orthogonal_tetrads(rays)
    edges = [(i, j) for i, j in combinations(range(len(rays)), 2) if np.dot(rays[i], rays[j]) == 0]
    gates = [controlled_reflection(v, f"A{i}") for i, v in enumerate(vectors)]
    names = sys.argv[1:] or BACKENDS
    print(f"{SHOTS} shots per circuit, input |00>, one fixed placement per device, ALAP scheduling.")
    for name in names:
        run_device(name, rays, vectors, tetrads, edges, gates)


if __name__ == "__main__":
    main()
