import hashlib
import math
import multiprocessing
import os
import random
import time


def extreme_cpu_worker(worker_id: int, seconds: float) -> dict:
    """Sustained multi-layered CPU load: trig, big-int modular math, primes, and SHA-256."""
    start = time.perf_counter()
    deadline = start + seconds
    blocks = 0
    acc = 1.23456789
    big_state = 9876543219876543210123456789
    primes = 0
    digest = hashlib.sha512(f"extreme-{worker_id}".encode()).digest()

    while time.perf_counter() < deadline:
        for step in range(40_000):
            n = blocks * 40_000 + step + 3

            # Heavy floating-point chain
            x = math.sin(n * 0.000013) * math.cos(n * 0.000029) + math.sqrt(n)
            y = math.atan2(x, math.sqrt(n + 1.5)) * math.exp((x % 1.0) * 0.5)
            acc = (acc * 1.000000037 + abs(y)) % 1_000_000_007.0

            # Big-integer arithmetic load
            big_state = (big_state * 6364136223846793005 + n * 1442695040888963407) & ((1 << 256) - 1)

            # Inner divisor loop on multiples of 67
            if n % 67 == 0:
                limit = int(math.isqrt(n))
                is_prime = True
                for d in range(3, limit + 1, 2):
                    if n % d == 0:
                        is_prime = False
                        break
                if is_prime:
                    primes += 1

        digest = hashlib.sha512(
            digest + f"{acc:.8f}:{big_state}".encode()
        ).digest()
        blocks += 1

    elapsed = time.perf_counter() - start
    return {
        "worker_id": worker_id,
        "elapsed": round(elapsed, 2),
        "ops": blocks * 40_000,
        "primes": primes,
        "acc": round(acc, 4),
        "tag": digest[:4].hex(),
    }


def ram_worker(proc_id: int, mb_per_proc: int, passes: int) -> dict:
    """Allocates `mb_per_proc` MB in a separate process and thrashes pages across passes."""
    size_bytes = mb_per_proc * 1024 * 1024
    buf = bytearray(size_bytes)
    stride = 4096
    num_pages = size_bytes // stride

    # Commit pages
    for i in range(0, size_bytes, stride):
        buf[i] = (proc_id + (i >> 12)) & 0xFF

    rng = random.Random(1000 + proc_id)
    checksum = 0
    t0 = time.perf_counter()

    for p in range(passes):
        idx = rng.randrange(num_pages)
        for _ in range(num_pages):
            off = idx * stride
            val = (buf[off] + p + proc_id + 1) & 0xFF
            buf[off] = val
            checksum = (checksum + val) & 0xFFFFFFFF
            idx = (idx + 2654435761) % num_pages

    elapsed = time.perf_counter() - t0
    del buf
    return {
        "proc_id": proc_id,
        "mb": mb_per_proc,
        "passes": passes,
        "elapsed": round(elapsed, 2),
        "checksum": checksum,
    }


def optional_matrix_stage(matrix_size: int = 6144, rounds: int = 12) -> None:
    """Runs heavy matrix workload on GPU (PyTorch CUDA) or CPU (PyTorch/NumPy) if installed."""
    try:
        import torch  # type: ignore

        device = "cuda" if torch.cuda.is_available() else "cpu"
        print(f"\n[Matrix Stage] PyTorch on '{device}' ({matrix_size}x{matrix_size}, {rounds} rounds)...")
        t0 = time.perf_counter()
        a = torch.randn((matrix_size, matrix_size), device=device, dtype=torch.float32)
        b = torch.randn((matrix_size, matrix_size), device=device, dtype=torch.float32)
        for r in range(rounds):
            c = torch.matmul(a, b)
            a = c / (torch.max(torch.abs(c)) + 1e-6)
            if device == "cuda":
                torch.cuda.synchronize()
            print(f"  Round {r + 1}/{rounds} done")
        print(f"[Matrix Stage] Completed in {time.perf_counter() - t0:.2f}s")
        return
    except ImportError:
        pass

    try:
        import numpy as np  # type: ignore

        print(f"\n[Matrix Stage] NumPy ({matrix_size}x{matrix_size}, {rounds} rounds)...")
        t0 = time.perf_counter()
        rng = np.random.default_rng(999)
        a = rng.standard_normal((matrix_size, matrix_size), dtype=np.float32)
        b = rng.standard_normal((matrix_size, matrix_size), dtype=np.float32)
        for r in range(rounds):
            c = a @ b
            a = c / (np.max(np.abs(c)) + 1e-6)
            print(f"  Round {r + 1}/{rounds} done")
        print(f"[Matrix Stage] Completed in {time.perf_counter() - t0:.2f}s")
    except ImportError:
        print("\n[Matrix Stage] NumPy/PyTorch installed nahi hain — skip kiya gaya.")


def main() -> None:
    cores = os.cpu_count() or 4

    # === APNE SYSTEM KE HISAB SE ADJUST KAREIN ===
    cpu_seconds_per_core = 30.0   # Har core kitne seconds full load par chalay
    ram_workers = min(cores, 4)   # Kitne parallel processes RAM thrash karein
    mb_per_ram_worker = 1536      # Har RAM worker kitne MB le (total = ram_workers * mb_per_ram_worker)
    ram_passes = 6                # Har process mein kitne read/write passes
    # =============================================

    total_ram_mb = ram_workers * mb_per_ram_worker
    print("=" * 52)
    print("        EXTREME PYTHON DEVICE STRESS TEST")
    print("=" * 52)
    print(f"CPU Cores           : {cores}")
    print(f"CPU Time / Core     : {cpu_seconds_per_core}s")
    print(f"Parallel RAM Load   : {ram_workers} x {mb_per_ram_worker} MB = {total_ram_mb} MB ({ram_passes} passes)")
    print("Starting...\n")

    t_start = time.perf_counter()

    # 1. All-core CPU test
    with multiprocessing.Pool(processes=cores) as pool:
        cpu_tasks = [(i, cpu_seconds_per_core) for i in range(cores)]
        cpu_results = pool.starmap(extreme_cpu_worker, cpu_tasks)

    print("--- CPU Results ---")
    for r in cpu_results:
        print(
            f"  Core {r['worker_id']:>2}: {r['ops']:>12,} ops | "
            f"Primes: {r['primes']:>6} | Acc: {r['acc']} | #{r['tag']}"
        )

    # 2. Parallel RAM test
    print("\n--- Parallel RAM Results ---")
    with multiprocessing.Pool(processes=ram_workers) as pool:
        ram_tasks = [(i, mb_per_ram_worker, ram_passes) for i in range(ram_workers)]
        ram_results = pool.starmap(ram_worker, ram_tasks)

    for rr in ram_results:
        print(
            f"  RAM-{rr['proc_id']}: {rr['mb']} MB x {rr['passes']} passes in "
            f"{rr['elapsed']}s | Sum: {rr['checksum']}"
        )

    # 3. Optional NumPy / PyTorch matrix test
    optional_matrix_stage(matrix_size=6144, rounds=12)

    print(f"\nTotal time: {time.perf_counter() - t_start:.2f}s")


if __name__ == "__main__":
    main()
