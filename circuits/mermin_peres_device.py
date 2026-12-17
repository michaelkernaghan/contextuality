"""Mermin-Peres square on simulated copies of real IBM devices.

Uses the calibration snapshots shipped in qiskit-ibm-runtime's fake backends:
real coupling map, native gates, per-qubit gate and readout errors, T1/T2.
Circuits are transpiled to each device (best of several seeds by two-qubit
gate count) and scheduled, so idle qubits pick up relaxation during delays.

No IBM account is used. The snapshots are frozen calibration data, not
today's device.
"""
import sys
from pathlib import Path

from qiskit import QuantumCircuit
from qiskit.transpiler import generate_preset_pass_manager
from qiskit_aer import AerSimulator
from qiskit_ibm_runtime import fake_provider

sys.path.insert(0, str(Path(__file__).parent))
from mermin_peres_square import CONTEXTS, SIGNS, context_circuit  # noqa: E402

BACKENDS = ["FakeSherbrooke", "FakeTorino", "FakeFez", "FakeKingston"]
SEEDS = range(20)
SHOTS = 20000


def two_qubit_count(qc: QuantumCircuit) -> int:
    return sum(1 for inst in qc.data if inst.operation.num_qubits == 2)


def best_transpile(qc: QuantumCircuit, backend) -> QuantumCircuit:
    """Lowest two-qubit gate count over SEEDS, with ALAP scheduling."""
    best = None
    for seed in SEEDS:
        pm = generate_preset_pass_manager(
            optimization_level=3, backend=backend, seed_transpiler=seed, scheduling_method="alap"
        )
        candidate = pm.run(qc)
        if best is None or two_qubit_count(candidate) < two_qubit_count(best):
            best = candidate
    return best


def run_counts(qc: QuantumCircuit, sim: AerSimulator) -> dict[str, int]:
    return sim.run(qc, shots=SHOTS).result().get_counts()


def parity_mean(counts: dict[str, int]) -> float:
    return sum(n * (-1) ** bits.count("1") for bits, n in counts.items()) / SHOTS


def agreement(counts: dict[str, int]) -> float:
    return sum(n for bits, n in counts.items() if bits[-1] == bits[-3]) / SHOTS


def main() -> None:
    print(f"{SHOTS} shots per circuit, input |00>, best of {len(SEEDS)} transpiler seeds.")
    print("2q = two-qubit gates per context circuit after routing (min-max over the six).")
    print()
    print("device           qubits  2q gates   chi     above 4?  repeat  control")
    for name in BACKENDS:
        backend = getattr(fake_provider, name)()
        # from_backend attaches a RelaxationNoisePass, so scheduled delays decay
        # with each qubit's T1/T2 (it does not show in noise_instructions).
        sim = AerSimulator.from_backend(backend, seed_simulator=7)

        chi = 0.0
        gate_counts = []
        for ctx_name, ctx in CONTEXTS.items():
            tqc = best_transpile(context_circuit(ctx, None), backend)
            gate_counts.append(two_qubit_count(tqc))
            chi += SIGNS[ctx_name] * parity_mean(run_counts(tqc, sim))

        rep = agreement(run_counts(best_transpile(context_circuit(["XX", "ZZ", "XX"], None), backend), sim))
        ctl = agreement(run_counts(best_transpile(context_circuit(["XI", "ZI", "XI"], None), backend), sim))
        print(
            f"{name:16s} {backend.num_qubits:5d}   {min(gate_counts):2d}-{max(gate_counts):2d}    "
            f"{chi:6.3f}    {'yes' if chi > 4 else 'no':3s}      {rep:.3f}   {ctl:.3f}"
        )


if __name__ == "__main__":
    main()
