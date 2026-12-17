import hashlib
import math
import multiprocessing
import os
import random
import time


def heavy_cpu_worker(worker_id: int, seconds: float) -> dict:
    """Pushes a single core hard with math, prime checks, and hashing for `seconds`."""
    start = time.perf_counter()
    deadline = start + seconds
    ops = 0
    acc = 1.0001
    primes = 0

    # Pre-seed a digest
    digest = hashlib.sha256(f"worker-{worker_id}".encode()).digest()

    while time.perf_counter() < deadline:
        # Run tight blocks so time.perf_counter() isn't called every single op
        for step in range(50_000):
            n = ops + step + 2
            x = math.sin(n * 1e-5) * math.cos(n * 2e-5) + math.sqrt(n)
            acc = (acc * 1.000000019 + abs(x)) % 1_000_000_007.0

            # Heavy inner prime trial division on multiples of 101
            if n % 101 == 0:
                limit = int(math.isqrt(n))
                is_p = True
                for d in range(3, limit + 1, 2):
                    if n % d == 0:
                        is_p = False
                        break
                if is_p:
                    primes += 1

        # Hash mix every 50k ops
        digest = hashlib.sha256(digest + acc.hex().encode()).digest()
        ops += 50_000

    elapsed = time.perf_counter() - start
    return {
        "worker_id": worker_id,
        "elapsed": round(elapsed, 2),
        "ops": ops,
        "primes": primes,
        "acc": round(acc, 2),
        "sig": digest[:4].hex(),
    }


def heavy_ram_thrasher(total_mb: int = 4096, passes: int = 5) -> None:
    """Allocates large memory and performs non-sequential reads/writes to stress RAM & cache."""
    print(f"\n[RAM Thrasher] Allocating {total_mb} MB and running {passes} heavy passes...")
    size_bytes = total_mb * 1024 * 1024
    t0 = time.perf_counter()
    buf = bytearray(size_bytes)

    # Initial page fault fill
    for i in range(0, size_bytes, 4096):
        buf[i] = (i >> 12) & 0xFF

    rng = random.Random(42)
    stride = 4096
    num_pages = size_bytes // stride
    checksum = 0

    for p in range(passes):
        p_start = time.perf_counter()
        # Pseudo-random jump across pages to defeat prefetchers
        idx = rng.randrange(num_pages)
        for _ in range(num_pages):
            offset = idx * stride
            val = buf[offset]
            new_val = (val + p + 1) & 0xFF
            buf[offset] = new_val
            checksum = (checksum + new_val) & 0xFFFFFFFF
            # LCG jump (coprime step)
            idx = (idx + 2654435761) % num_pages
        print(f"  Pass {p + 1}/{passes} done in {time.perf_counter() - p_start:.2f}s")

    del buf
    print(f"[RAM Thrasher] Finished in {time.perf_counter() - t0:.2f}s | Checksum: {checksum}")


def optional_numpy_gpu_test(matrix_size: int = 4096, rounds: int = 8) -> None:
    """Runs heavy matrix multiplications on GPU (PyTorch) or CPU (NumPy) if installed."""
    try:
        import torch  # type: ignore

        device = "cuda" if torch.cuda.is_available() else "cpu"
        print(f"\n[Matrix/GPU Test] Using PyTorch on '{device}' ({matrix_size}x{matrix_size}, {rounds} rounds)...")
        t0 = time.perf_counter()
        a = torch.randn((matrix_size, matrix_size), device=device, dtype=torch.float32)
        b = torch.randn((matrix_size, matrix_size), device=device, dtype=torch.float32)
        for r in range(rounds):
            c = torch.matmul(a, b)
            a = c / (torch.max(torch.abs(c)) + 1e-6)
            if device == "cuda":
                torch.cuda.synchronize()
            print(f"  Matrix round {r + 1}/{rounds} complete")
        print(f"[Matrix/GPU Test] Done in {time.perf_counter() - t0:.2f}s")
        return
    except ImportError:
        pass

    try:
        import numpy as np  # type: ignore

        print(f"\n[Matrix Test] Using NumPy ({matrix_size}x{matrix_size}, {rounds} rounds)...")
        t0 = time.perf_counter()
        rng = np.random.default_rng(123)
        a = rng.standard_normal((matrix_size, matrix_size), dtype=np.float32)
        b = rng.standard_normal((matrix_size, matrix_size), dtype=np.float32)
        for r in range(rounds):
            c = a @ b
            a = c / (np.max(np.abs(c)) + 1e-6)
            print(f"  Matrix round {r + 1}/{rounds} complete")
        print(f"[Matrix Test] Done in {time.perf_counter() - t0:.2f}s")
    except ImportError:
        print("\n[Matrix/GPU Test] NumPy/PyTorch not installed — skipping.")


def main() -> None:
    cores = os.cpu_count() or 4

    # === TUNE THESE FOR YOUR MACHINE ===
    cpu_seconds_per_core = 15.0  # Har core kitne seconds full load par chalay
    ram_total_mb = 4096          # Apni free RAM dekh kar barhayein (e.g. 8192 for 8 GB)
    ram_passes = 5               # RAM par kitne heavy read/write passes hon
    # ==================================

    print("=" * 48)
    print("       ULTRA-HEAVY PYTHON STRESS TEST")
    print("=" * 48)
    print(f"CPU Cores          : {cores}")
    print(f"CPU Duration/Core  : {cpu_seconds_per_core}s (Total ~{cores * cpu_seconds_per_core:.0f}s core-sec)")
    print(f"RAM Target         : {ram_total_mb} MB x {ram_passes} passes")
    print("Starting...\n")

    t_start = time.perf_counter()

    with multiprocessing.Pool(processes=cores) as pool:
        tasks = [(i, cpu_seconds_per_core) for i in range(cores)]
        results = pool.starmap(heavy_cpu_worker, tasks)

    for r in results:
        print(
            f"  Core {r['worker_id']:>2}: {r['ops']:>12,} ops | "
            f"Primes: {r['primes']:>6} | Acc: {r['acc']} | #{r['sig']}"
        )

    heavy_ram_thrasher(total_mb=ram_total_mb, passes=ram_passes)
    optional_numpy_gpu_test(matrix_size=4096, rounds=8)

    print(f"\nTotal wall time: {time.perf_counter() - t_start:.2f}s")


if __name__ == "__main__":
    main()
