"""Mermin-Peres square on a real IBM Quantum device.

Credentials come from the environment only (never from this file):
  QISKIT_IBM_TOKEN     IBM Cloud API key
  QISKIT_IBM_INSTANCE  instance CRN from the IBM Quantum Platform dashboard

Usage:
  python mermin_peres_hardware.py                 dry run: build circuits, no network
  python mermin_peres_hardware.py --submit        send one job to the least busy device
  python mermin_peres_hardware.py --submit --backend ibm_fez
  python mermin_peres_hardware.py --result JOB_ID fetch a finished job and print chi

One job holds eight circuits: the six contexts, the repeat check (XX, ZZ, XX)
and the anticommuting control (XI, ZI, XI).
"""
import argparse
import os
import sys
from pathlib import Path

from qiskit import QuantumCircuit
from qiskit.transpiler import generate_preset_pass_manager

sys.path.insert(0, str(Path(__file__).parent))
from mermin_peres_square import CONTEXTS, SIGNS, context_circuit  # noqa: E402

SHOTS = 4000
SEEDS = range(20)
LABELS: list[str] = list(CONTEXTS) + ["repeat", "control"]


def logical_circuits() -> list[QuantumCircuit]:
    circuits = [context_circuit(ctx, None) for ctx in CONTEXTS.values()]
    circuits.append(context_circuit(["XX", "ZZ", "XX"], None))
    circuits.append(context_circuit(["XI", "ZI", "XI"], None))
    return circuits


def two_qubit_count(qc: QuantumCircuit) -> int:
    return sum(1 for inst in qc.data if inst.operation.num_qubits == 2)


def best_transpile(qc: QuantumCircuit, backend) -> QuantumCircuit:
    best = None
    for seed in SEEDS:
        pm = generate_preset_pass_manager(optimization_level=3, backend=backend, seed_transpiler=seed)
        candidate = pm.run(qc)
        if best is None or two_qubit_count(candidate) < two_qubit_count(best):
            best = candidate
    return best


def connect():
    from qiskit_ibm_runtime import QiskitRuntimeService

    token = os.environ.get("QISKIT_IBM_TOKEN")
    instance = os.environ.get("QISKIT_IBM_INSTANCE")
    if not token or not instance:
        sys.exit("QISKIT_IBM_TOKEN and QISKIT_IBM_INSTANCE must both be set in the environment.")
    return QiskitRuntimeService(channel="ibm_quantum_platform", token=token, instance=instance)


def submit(backend_name: str | None) -> None:
    from qiskit_ibm_runtime import SamplerV2

    service = connect()
    backend = service.backend(backend_name) if backend_name else service.least_busy(
        operational=True, simulator=False, min_num_qubits=5
    )
    circuits = [best_transpile(qc, backend) for qc in logical_circuits()]
    for label, qc in zip(LABELS, circuits):
        print(f"{label:8s} two-qubit gates: {two_qubit_count(qc)}")
    job = SamplerV2(mode=backend).run(circuits, shots=SHOTS)
    print(f"backend: {backend.name}")
    print(f"job id:  {job.job_id()}")
    print("Fetch with:  python mermin_peres_hardware.py --result " + job.job_id())


def report(job_id: str) -> None:
    job = connect().job(job_id)
    status = str(job.status())
    print(f"status: {status}")
    if "DONE" not in status.upper():
        sys.exit(1)
    result = job.result()
    counts = {label: result[i].data.out.get_counts() for i, label in enumerate(LABELS)}
    chi = 0.0
    for name in CONTEXTS:
        shots = sum(counts[name].values())
        mean = sum(n * (-1) ** bits.count("1") for bits, n in counts[name].items()) / shots
        chi += SIGNS[name] * mean
        print(f"{name}: {mean:+.3f}")
    for label in ("repeat", "control"):
        shots = sum(counts[label].values())
        same = sum(n for bits, n in counts[label].items() if bits[-1] == bits[-3]) / shots
        print(f"{label} agreement: {same:.3f}")
    print(f"chi = {chi:.3f}   (noncontextual bound 4, quantum 6)")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--submit", action="store_true")
    parser.add_argument("--backend")
    parser.add_argument("--result", metavar="JOB_ID")
    args = parser.parse_args()
    if args.result:
        report(args.result)
    elif args.submit:
        submit(args.backend)
    else:
        circuits = logical_circuits()
        print(f"dry run: {len(circuits)} circuits, {SHOTS} shots each, nothing sent")
        for label, qc in zip(LABELS, circuits):
            print(f"{label:8s} qubits {qc.num_qubits}, two-qubit gates before routing: {two_qubit_count(qc)}")


if __name__ == "__main__":
    main()
