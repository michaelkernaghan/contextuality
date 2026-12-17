"""Mermin-Peres square: state-independent contextuality test in Qiskit.

Two system qubits (q0, q1) plus three ancillas. Each of the three commuting
Pauli observables in a context is read out non-destructively onto its own
ancilla (H, controlled-Pauli, H), one after the other. Only the ancillas are
measured, so the system is never measured directly.

Cabello's combination: chi = R1 + R2 + R3 + C1 + C2 - C3
  noncontextual bound: 4      quantum value: 6 (any input state)
"""
from itertools import product

import numpy as np
from qiskit import ClassicalRegister, QuantumCircuit, QuantumRegister
from qiskit.primitives import StatevectorSampler
from qiskit.quantum_info import random_statevector

# Each label is "<pauli on q0><pauli on q1>".
SQUARE: list[list[str]] = [
    ["XI", "IX", "XX"],
    ["IZ", "ZI", "ZZ"],
    ["XZ", "ZX", "YY"],
]
ROWS: list[list[str]] = SQUARE
COLS: list[list[str]] = [[SQUARE[r][c] for r in range(3)] for c in range(3)]
CONTEXTS: dict[str, list[str]] = {
    "R1": ROWS[0], "R2": ROWS[1], "R3": ROWS[2],
    "C1": COLS[0], "C2": COLS[1], "C3": COLS[2],
}
SIGNS: dict[str, int] = {"R1": 1, "R2": 1, "R3": 1, "C1": 1, "C2": 1, "C3": -1}


def measure_pauli(qc: QuantumCircuit, label: str, ancilla: int) -> None:
    """Copy the +1/-1 eigenvalue of a two-qubit Pauli onto an ancilla (0 -> +1)."""
    qc.h(ancilla)
    for qubit, pauli in enumerate(label):
        if pauli == "X":
            qc.cx(ancilla, qubit)
        elif pauli == "Y":
            qc.cy(ancilla, qubit)
        elif pauli == "Z":
            qc.cz(ancilla, qubit)
    qc.h(ancilla)


def context_circuit(context: list[str], state: np.ndarray | None) -> QuantumCircuit:
    sys_reg = QuantumRegister(2, "q")
    anc_reg = QuantumRegister(3, "a")
    out = ClassicalRegister(3, "out")
    qc = QuantumCircuit(sys_reg, anc_reg, out)
    if state is not None:
        qc.prepare_state(state, [0, 1])
    for k, label in enumerate(context):
        measure_pauli(qc, label, 2 + k)
        qc.barrier()
    qc.measure(anc_reg, out)
    return qc


def context_expectation(context: list[str], state: np.ndarray | None, shots: int) -> float:
    """Mean of the product of the three sequential outcomes."""
    result = StatevectorSampler().run([context_circuit(context, state)], shots=shots).result()
    counts = result[0].data.out.get_counts()
    total = sum(n * (-1) ** bits.count("1") for bits, n in counts.items())
    return total / shots


def chi(state: np.ndarray | None, shots: int) -> tuple[float, dict[str, float]]:
    values = {name: context_expectation(ctx, state, shots) for name, ctx in CONTEXTS.items()}
    return sum(SIGNS[n] * v for n, v in values.items()), values


def noncontextual_maximum() -> int:
    """Brute force over all 2^9 pre-assigned +1/-1 values for the nine observables."""
    best = -99
    for assignment in product([1, -1], repeat=9):
        v = dict(zip([p for row in SQUARE for p in row], assignment))
        total = sum(SIGNS[n] * np.prod([v[p] for p in ctx]) for n, ctx in CONTEXTS.items())
        best = max(best, int(total))
    return best


def main() -> None:
    shots = 4000
    bell = np.array([1, 0, 0, 1]) / np.sqrt(2)
    states: dict[str, np.ndarray | None] = {
        "|00>": None,
        "Bell (|00>+|11>)/sqrt2": bell,
        "random state 1": random_statevector(4, seed=1).data,
        "random state 2": random_statevector(4, seed=2).data,
    }
    print(f"noncontextual maximum (brute force, 512 assignments): {noncontextual_maximum()}")
    print(f"shots per context: {shots}")
    for name, state in states.items():
        total, values = chi(state, shots)
        detail = "  ".join(f"{k}={v:+.3f}" for k, v in values.items())
        print(f"{name:26s} chi = {total:.3f}   {detail}")
    print()
    print(context_circuit(CONTEXTS["C3"], None).draw(output="text"))
    print()
    noise_sweep(shots=20000)


# --- Noisy runs (needs qiskit-aer) -----------------------------------------

def noisy_backend(p2: float):
    """Depolarizing noise: p2 on two-qubit gates, p2/10 on H, p2 readout flip.

    p2 = 0 returns a noiseless Aer backend.
    """
    from qiskit_aer import AerSimulator
    from qiskit_aer.noise import NoiseModel, ReadoutError, depolarizing_error

    if p2 == 0:
        return AerSimulator(seed_simulator=7)
    model = NoiseModel()
    model.add_all_qubit_quantum_error(depolarizing_error(p2 / 10, 1), ["h"])
    model.add_all_qubit_quantum_error(depolarizing_error(p2, 2), ["cx", "cy", "cz"])
    model.add_all_qubit_readout_error(ReadoutError([[1 - p2, p2], [p2, 1 - p2]]))
    return AerSimulator(noise_model=model, basis_gates=["h", "cx", "cy", "cz"], seed_simulator=7)


def run_counts(qc: QuantumCircuit, backend, shots: int) -> dict[str, int]:
    return backend.run(qc, shots=shots).result().get_counts()


def noisy_chi(backend, shots: int) -> float:
    total = 0.0
    for name, ctx in CONTEXTS.items():
        counts = run_counts(context_circuit(ctx, None), backend, shots)
        mean = sum(n * (-1) ** bits.count("1") for bits, n in counts.items()) / shots
        total += SIGNS[name] * mean
    return total


def repeat_agreement(first: str, middle: str, backend, shots: int) -> float:
    """Measure `first`, then `middle`, then `first` again; fraction where the
    two readings of `first` agree. Compatible pair -> 1, anticommuting -> 0.5."""
    counts = run_counts(context_circuit([first, middle, first], None), backend, shots)
    same = sum(n for bits, n in counts.items() if bits[-1] == bits[-3])
    return same / shots


def noise_sweep(shots: int) -> None:
    print("Noise sweep, input |00>. p2 = two-qubit depolarizing and readout-flip")
    print(f"probability; H gates get p2/10. {shots} shots per circuit.")
    print("repeat: XX, ZZ, XX again (compatible).  control: XI, ZI, XI again (anticommuting).")
    print()
    print("   p2      chi    above 4?   repeat   control")
    for p2 in [0.0, 0.001, 0.003, 0.01, 0.02, 0.03, 0.04, 0.05, 0.07, 0.10]:
        backend = noisy_backend(p2)
        value = noisy_chi(backend, shots)
        rep = repeat_agreement("XX", "ZZ", backend, shots)
        ctl = repeat_agreement("XI", "ZI", backend, shots)
        print(f"{p2:6.3f}  {value:7.3f}    {'yes' if value > 4 else 'no':3s}      {rep:.3f}    {ctl:.3f}")


if __name__ == "__main__":
    main()
