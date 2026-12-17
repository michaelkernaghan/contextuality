"""Peres-24 ray test: sequential ray measurements with ancilla readout.

Each ray v gets one fixed two-outcome measurement, the +1/-1 observable
A_v = I - 2|v><v|, read onto an ancilla (H, controlled-A_v, H). An ancilla
reading 1 means "the ray fired". The system qubits are never measured.

Two state-independent tests:

  Pair test    S = sum_i P(i fires) - sum_{i,j orthogonal} P(i and j both fire)
               noncontextual bound = independence number of the orthogonality
               graph; quantum value 6.
  Basis test   T = - sum_bases <A_a A_b A_c A_d>, four rays measured in
               sequence; quantum value 24 (exactly one ray fires per basis).

Two ways of running them:

  deferred     one ancilla per ray, all read at the end. Exact statevector
               probabilities, no shots.
  mid-circuit  ONE ancilla, measured and reset after every ray, so each ray is
               really measured before the next one starts. Three qubits in
               total. Shot-based (Aer).

Every ray readout is fenced by barriers so a compiler cannot merge gates
across rays. compile_check() transpiles every pair circuit and confirms that
each ray's compiled gate sequence is identical in every context and position.

Both noncontextual bounds are found by brute force over all 2^24 assignments.
"""
import sys
from itertools import combinations
from pathlib import Path

import numpy as np
from qiskit import ClassicalRegister, QuantumCircuit, QuantumRegister, transpile
from qiskit.circuit.library import UnitaryGate
from qiskit.quantum_info import Statevector, random_statevector

sys.path.insert(0, str(Path(__file__).parent))
from peres24_bases import orthogonal_tetrads, peres_rays, unit  # noqa: E402

N_BITS = 24
SHOTS = 4000
NATIVE_GATES = ["cz", "rz", "sx", "x"]


def controlled_reflection(v: np.ndarray, label: str) -> UnitaryGate:
    """Controlled-(I - 2|v><v|) on qargs [q0, q1, ancilla], ancilla as control."""
    reflection = np.eye(4) - 2 * np.outer(v, v.conj())
    full = np.block([[np.eye(4), np.zeros((4, 4))], [np.zeros((4, 4)), reflection]])
    return UnitaryGate(full, label=label)


# --- deferred: one ancilla per ray, exact ----------------------------------

def sequence_circuit(ray_ids: tuple[int, ...], gates: list[UnitaryGate], state: np.ndarray | None) -> QuantumCircuit:
    """Measure the given rays one after another, ray k onto ancilla k."""
    qc = QuantumCircuit(2 + len(ray_ids))
    if state is not None:
        qc.prepare_state(state, [0, 1])
    for k, ray in enumerate(ray_ids):
        anc = 2 + k
        qc.barrier()
        qc.h(anc)
        qc.append(gates[ray], [0, 1, anc])
        qc.h(anc)
    return qc


def ancilla_probs(ray_ids: tuple[int, ...], gates: list[UnitaryGate], state: np.ndarray | None) -> np.ndarray:
    """Exact joint distribution of the ancillas; bit k of the index is ray k."""
    qc = sequence_circuit(ray_ids, gates, state)
    return Statevector(qc).probabilities(qargs=list(range(2, 2 + len(ray_ids))))


def pair_value(rays_n: int, edges: list[tuple[int, int]], gates, state) -> tuple[float, float]:
    singles = sum(ancilla_probs((i,), gates, state)[1] for i in range(rays_n))
    both = sum(ancilla_probs(e, gates, state)[3] for e in edges)
    return singles, both


def basis_value(tetrads: list[tuple[int, ...]], gates, state) -> float:
    total = 0.0
    for t in tetrads:
        probs = ancilla_probs(t, gates, state)
        total -= sum(p * (-1) ** bin(idx).count("1") for idx, p in enumerate(probs))
    return total


# --- mid-circuit: one reused ancilla, measured and reset after each ray -----

def midcircuit_circuit(ray_ids: tuple[int, ...], gates: list[UnitaryGate], state: np.ndarray | None) -> QuantumCircuit:
    """Ray k is read onto the single ancilla, measured into bit k, then reset."""
    system = QuantumRegister(2, "q")
    ancilla = QuantumRegister(1, "a")
    out = ClassicalRegister(len(ray_ids), "out")
    qc = QuantumCircuit(system, ancilla, out)
    if state is not None:
        qc.prepare_state(state, [0, 1])
    qc.barrier()
    for k, ray in enumerate(ray_ids):
        qc.h(2)
        qc.append(gates[ray], [0, 1, 2])
        qc.h(2)
        qc.measure(2, out[k])
        qc.reset(2)
        qc.barrier()
    return qc


def midcircuit_counts(circuits: list[QuantumCircuit], backend) -> list[dict[str, int]]:
    compiled = transpile(circuits, backend, optimization_level=0)
    return backend.run(compiled, shots=SHOTS).result().get_counts()


def midcircuit_values(rays_n, edges, tetrads, gates, state, backend) -> tuple[float, float, float, float]:
    """Returns S, its standard error, T, its standard error."""
    singles = midcircuit_counts([midcircuit_circuit((i,), gates, state) for i in range(rays_n)], backend)
    pairs = midcircuit_counts([midcircuit_circuit(e, gates, state) for e in edges], backend)
    bases = midcircuit_counts([midcircuit_circuit(t, gates, state) for t in tetrads], backend)

    p_single = [c.get("1", 0) / SHOTS for c in singles]
    p_both = [c.get("11", 0) / SHOTS for c in pairs]
    s_val = sum(p_single) - sum(p_both)
    s_err = np.sqrt(sum(p * (1 - p) / SHOTS for p in p_single + p_both))

    means = [sum(n * (-1) ** bits.count("1") for bits, n in c.items()) / SHOTS for c in bases]
    t_val = -sum(means)
    t_err = np.sqrt(sum((1 - m * m) / SHOTS for m in means))
    return s_val, s_err, t_val, t_err


# --- compiled context-independence -----------------------------------------

def compiled_segments(qc: QuantumCircuit) -> list[tuple]:
    """Gate sequence of each barrier-fenced block, ignoring measure and reset."""
    compiled = transpile(qc, basis_gates=NATIVE_GATES, optimization_level=3, seed_transpiler=0)
    blocks: list[list[tuple]] = [[]]
    for inst in compiled.data:
        name = inst.operation.name
        if name == "barrier":
            blocks.append([])
        elif name not in ("measure", "reset"):
            params = tuple(round(float(p), 9) for p in inst.operation.params)
            qubits = tuple(compiled.find_bit(q).index for q in inst.qubits)
            blocks[-1].append((name, params, qubits))
    return [tuple(b) for b in blocks if b]


def compile_check(edges: list[tuple[int, int]], gates: list[UnitaryGate]) -> None:
    """Every occurrence of a ray, first or second in a pair, must compile the same."""
    seen: dict[int, set[tuple]] = {}
    occurrences = 0
    for i, j in edges:
        for ordered in ((i, j), (j, i)):
            blocks = compiled_segments(midcircuit_circuit(ordered, gates, None))
            if len(blocks) != 2:
                raise RuntimeError(f"pair {ordered}: expected 2 fenced blocks, got {len(blocks)}")
            for ray, block in zip(ordered, blocks):
                seen.setdefault(ray, set()).add(block)
                occurrences += 1
    distinct = [len(v) for v in seen.values()]
    two_q = [sum(1 for op in next(iter(v)) if len(op[2]) == 2) for v in seen.values()]
    print(f"compiled to {NATIVE_GATES}, optimization level 3:")
    print(f"  ray occurrences checked: {occurrences} across {2 * len(edges)} ordered pair circuits")
    print(f"  rays with exactly one compiled form: {sum(d == 1 for d in distinct)} of {len(seen)}")
    print(f"  two-qubit gates per ray readout: {min(two_q)} to {max(two_q)}")


# --- noncontextual bounds ---------------------------------------------------

def pair_bound(edges: list[tuple[int, int]]) -> int:
    """max over 0/1 assignments of (ones) - (orthogonal pairs both 1)."""
    a = np.arange(2 ** N_BITS, dtype=np.uint32)
    neighbours = [0] * N_BITS
    for i, j in edges:
        neighbours[i] |= 1 << j
        neighbours[j] |= 1 << i
    twice_edges = np.zeros(a.shape, dtype=np.int16)
    for i in range(N_BITS):
        bit = ((a >> np.uint32(i)) & np.uint32(1)).astype(np.int16)
        twice_edges += bit * np.bitwise_count(a & np.uint32(neighbours[i])).astype(np.int16)
    return int((np.bitwise_count(a).astype(np.int16) - twice_edges // 2).max())


def basis_bound(tetrads: list[tuple[int, ...]]) -> int:
    """max over +1/-1 assignments of -(sum over bases of the product of four)."""
    a = np.arange(2 ** N_BITS, dtype=np.uint32)
    score = np.zeros(a.shape, dtype=np.int8)
    for t in tetrads:
        mask = np.uint32(sum(1 << i for i in t))
        odd = (np.bitwise_count(a & mask) & 1).astype(np.int8)
        score += 2 * odd - 1
    return int(score.max())


def main() -> None:
    from qiskit_aer import AerSimulator

    rays = peres_rays()
    vectors = [unit(r) for r in rays]
    tetrads = orthogonal_tetrads(rays)
    edges = [(i, j) for i, j in combinations(range(len(rays)), 2) if np.dot(rays[i], rays[j]) == 0]
    gates = [controlled_reflection(v, f"A{i}") for i, v in enumerate(vectors)]
    print(f"rays {len(rays)}, orthogonal pairs {len(edges)}, bases {len(tetrads)}")

    states: dict[str, np.ndarray | None] = {
        "|00>": None,
        "Bell": np.array([1, 0, 0, 1]) / np.sqrt(2),
        "random 1": random_statevector(4, seed=1).data,
        "random 2": random_statevector(4, seed=2).data,
    }

    print()
    print("DEFERRED (one ancilla per ray, exact)")
    print("state      singles  coincidences  S (pair test)   T (basis test)")
    for name, state in states.items():
        singles, both = pair_value(len(rays), edges, gates, state)
        t_val = basis_value(tetrads, gates, state)
        print(f"{name:9s}  {singles:7.4f}   {both:10.2e}    {singles - both:7.4f}        {t_val:8.4f}")

    print()
    print(f"MID-CIRCUIT (one ancilla, measure and reset after each ray, {SHOTS} shots per circuit)")
    print("state      S (pair test)      T (basis test)")
    backend = AerSimulator(seed_simulator=7)
    for name, state in states.items():
        s_val, s_err, t_val, t_err = midcircuit_values(len(rays), edges, tetrads, gates, state, backend)
        print(f"{name:9s}  {s_val:6.3f} +- {s_err:.3f}    {t_val:7.3f} +- {t_err:.3f}")

    # Control: a non-orthogonal pair must show a nonzero coincidence,
    # otherwise the zero coincidences for orthogonal pairs would mean nothing.
    non_edge = next(
        (i, j) for i, j in combinations(range(len(rays)), 2)
        if (i, j) not in edges and abs(np.dot(vectors[i], vectors[j])) > 0
    )
    exact = ancilla_probs(non_edge, gates, states["random 1"])[3]
    counts = midcircuit_counts([midcircuit_circuit(non_edge, gates, states["random 1"])], backend)
    print()
    print(
        f"control, non-orthogonal rays {non_edge}, random 1: coincidence "
        f"{exact:.4f} exact, {counts.get('11', 0) / SHOTS:.4f} mid-circuit"
    )

    print()
    compile_check(edges, gates)

    print()
    print("noncontextual bounds, brute force over 2^24 assignments:")
    print(f"  pair test  S <= {pair_bound(edges)}    (quantum 6)")
    print(f"  basis test T <= {basis_bound(tetrads)}   (quantum 24)")


if __name__ == "__main__":
    main()
