"""Peres-24 in Qiskit: one measurement circuit per orthogonal basis.

Builds the 24 real rays in d=4, finds every orthogonal tetrad, and for each
tetrad builds the two-qubit unitary that rotates it onto the computational
basis. Checks, all exact (statevector, no shots):

  1. each basis circuit sends its own four rays to four distinct
     computational outcomes with probability 1;
  2. the six Mermin-Peres contexts have joint eigenbases that are six of the
     tetrads and together cover all 24 rays;
  3. no 0/1 assignment puts exactly one 1 in every tetrad (2^24 brute force),
     with a control on the six disjoint square bases, which must give 4^6.

Amplitude index i is Qiskit's |q1 q0> ordering throughout.
"""
from itertools import combinations, permutations, product

import numpy as np
from qiskit import QuantumCircuit, transpile
from qiskit.quantum_info import Clifford, Operator, Pauli, Statevector

TOL = 1e-9

# Each context: commuting two-qubit Paulis, labels in Qiskit order (q1 then q0).
SQUARE_CONTEXTS: dict[str, list[str]] = {
    "R1": ["XI", "IX", "XX"], "R2": ["IZ", "ZI", "ZZ"], "R3": ["XZ", "ZX", "YY"],
    "C1": ["XI", "IZ", "XZ"], "C2": ["IX", "ZI", "ZX"], "C3": ["XX", "ZZ", "YY"],
}


def canonical(v: tuple[int, ...]) -> tuple[int, ...]:
    """Fix the overall sign so the first nonzero entry is positive."""
    first = next(x for x in v if x != 0)
    return v if first > 0 else tuple(-x for x in v)


def peres_rays() -> list[tuple[int, ...]]:
    rays: set[tuple[int, ...]] = set()
    rays.update(canonical(p) for p in permutations((1, 0, 0, 0)))
    for i, j in combinations(range(4), 2):
        for s in (1, -1):
            v = [0, 0, 0, 0]
            v[i], v[j] = 1, s
            rays.add(canonical(tuple(v)))
    rays.update(canonical(s) for s in product((1, -1), repeat=4))
    return sorted(rays, reverse=True)


def orthogonal_tetrads(rays: list[tuple[int, ...]]) -> list[tuple[int, ...]]:
    orth = [[np.dot(a, b) == 0 for b in rays] for a in rays]
    return [
        t for t in combinations(range(len(rays)), 4)
        if all(orth[a][b] for a, b in combinations(t, 2))
    ]


def unit(v: tuple[int, ...]) -> np.ndarray:
    a = np.array(v, dtype=complex)
    return a / np.linalg.norm(a)


def basis_unitary(rays: list[tuple[int, ...]], tetrad: tuple[int, ...]) -> np.ndarray:
    """Rows are the basis vectors, so U|ray_k> = |k>."""
    return np.array([unit(rays[i]).conj() for i in tetrad])


def is_product(v: tuple[int, ...]) -> bool:
    return np.linalg.matrix_rank(np.array(v, dtype=float).reshape(2, 2), tol=TOL) == 1


def is_clifford(u: np.ndarray) -> bool:
    try:
        Clifford.from_operator(Operator(u))
    except Exception:
        return False
    return True


def check_basis_circuit(rays: list[tuple[int, ...]], tetrad: tuple[int, ...]) -> bool:
    u = basis_unitary(rays, tetrad)
    outcomes = []
    for i in tetrad:
        qc = QuantumCircuit(2)
        qc.prepare_state(unit(rays[i]), [0, 1])
        qc.unitary(u, [0, 1])
        probs = Statevector(qc).probabilities()
        if abs(probs.max() - 1.0) > 1e-9:
            return False
        outcomes.append(int(probs.argmax()))
    return sorted(outcomes) == [0, 1, 2, 3]


def cx_count(u: np.ndarray) -> int:
    qc = QuantumCircuit(2)
    qc.unitary(u, [0, 1])
    return transpile(qc, basis_gates=["cx", "u"], optimization_level=3).count_ops().get("cx", 0)


def square_tetrad(rays: list[tuple[int, ...]], paulis: list[str]) -> tuple[int, ...]:
    """Indices of the rays that are joint eigenvectors of every Pauli in the context."""
    mats = [Pauli(p).to_matrix() for p in paulis]
    found = []
    for i, r in enumerate(rays):
        v = unit(r)
        if all(abs(abs(np.vdot(v, m @ v)) - 1.0) < TOL for m in mats):
            found.append(i)
    return tuple(found)


def count_colourings(tetrads: list[tuple[int, ...]], n_rays: int) -> int:
    """Number of 0/1 assignments with exactly one 1 in each tetrad."""
    a = np.arange(2 ** n_rays, dtype=np.uint32)
    ok = np.ones(a.shape, dtype=bool)
    for t in tetrads:
        mask = np.uint32(sum(1 << i for i in t))
        x = a & mask
        ok &= (x != 0) & ((x & (x - np.uint32(1))) == 0)
    return int(ok.sum())


def main() -> None:
    rays = peres_rays()
    tetrads = orthogonal_tetrads(rays)
    print(f"rays: {len(rays)}   orthogonal tetrads: {len(tetrads)}")
    membership = [sum(i in t for t in tetrads) for i in range(len(rays))]
    print(f"bases per ray: min {min(membership)}, max {max(membership)}")

    square = {name: square_tetrad(rays, p) for name, p in SQUARE_CONTEXTS.items()}
    covered = sorted(i for t in square.values() for i in t)
    print(f"square contexts that are tetrads: {sum(t in tetrads for t in square.values())} of 6")
    print(f"rays covered by the six square contexts: {len(set(covered))} (no repeats: {len(covered) == len(set(covered))})")

    print()
    print("basis  rays (unnormalised)                                    kind       clifford  cx  check")
    passed = 0
    n_clifford = 0
    for k, t in enumerate(tetrads):
        u = basis_unitary(rays, t)
        n_prod = sum(is_product(rays[i]) for i in t)
        kind = {4: "product", 0: "entangled"}.get(n_prod, f"mixed {n_prod}p")
        cliff = is_clifford(u)
        ok = check_basis_circuit(rays, t)
        passed += ok
        n_clifford += cliff
        tag = next((n for n, s in square.items() if s == t), "")
        vecs = " ".join("(" + ",".join(f"{x:2d}" for x in rays[i]) + ")" for i in t)
        print(f"{k:3d}    {vecs}  {kind:10s} {str(cliff):8s}  {cx_count(u)}   {'ok' if ok else 'FAIL'} {tag}")

    print()
    print(f"basis circuits verified: {passed} of {len(tetrads)}")
    print(f"Clifford basis changes: {n_clifford} of {len(tetrads)}")
    control = count_colourings(list(square.values()), len(rays))
    print(f"control, colourings of the six disjoint square bases alone: {control} (expect {4 ** 6})")
    print(f"colourings with exactly one 1 in every tetrad: {count_colourings(tetrads, len(rays))}")


if __name__ == "__main__":
    main()
