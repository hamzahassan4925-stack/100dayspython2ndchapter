import multiprocessing
import os
import time
import math


def cpu_heavy_worker(worker_id: int, iterations: int) -> dict:
    """Heavy CPU-bound trigonometric, prime, and bit-mixing workload."""
    start = time.perf_counter()
    acc = 0.0
    prime_count = 0

    for n in range(2, iterations):
        # Heavy floating-point operations
        val = math.sin(n * 0.0001) * math.cos(n * 0.0002) + math.sqrt(n)
        acc += (val * 1.0000001) % 9973.0

        # Trial division check on selected numbers for extra CPU load
        if n % 97 == 0:
            is_prime = True
            limit = int(math.isqrt(n))
            for d in range(3, limit + 1, 2):
                if n % d == 0:
                    is_prime = False
                    break
            if is_prime:
                prime_count += 1

    elapsed = time.perf_counter() - start
    return {
        "worker_id": worker_id,
        "elapsed_sec": round(elapsed, 3),
        "acc": round(acc, 4),
        "primes_found": prime_count,
    }


def memory_heavy_stage(size_mb: int = 512, rounds: int = 4) -> None:
    """Allocates and touches large byte blocks to stress RAM & cache."""
    print(f"\n[RAM Stage] Allocating ~{size_mb} MB per round across {rounds} rounds...")
    chunk_bytes = size_mb * 1024 * 1024
    buffers = []

    for r in range(rounds):
        t0 = time.perf_counter()
        buf = bytearray(chunk_bytes)
        # Touch pages across the buffer so OS commits real memory
        for idx in range(0, chunk_bytes, 4096):
            buf[idx] = (r + idx) & 0xFF
        buffers.append(buf)
        print(f"  Round {r + 1}/{rounds} committed in {time.perf_counter() - t0:.2f}s")

    # Compute checksum over sampled bytes
    checksum = sum(b[i] for b in buffers for i in range(0, chunk_bytes, 65536))
    print(f"[RAM Stage] Sample checksum: {checksum}")

    # Release memory cleanly
    buffers.clear()
    print("[RAM Stage] Buffers cleared.")


def main() -> None:
    cores = os.cpu_count() or 4
    # Scale workload with available CPU cores
    iterations_per_core = 2_500_000
    ram_mb_per_round = 512
    ram_rounds = 3

    print("==========================================")
    print("   PYTHON HEAVY WORKLOAD STRESS TEST")
    print("==========================================")
    print(f"Detected CPU Cores : {cores}")
    print(f"Iterations / Core  : {iterations_per_core:,}")
    print(f"RAM Target         : ~{ram_mb_per_round * ram_rounds} MB peak")
    print("Starting...\n")

    overall_start = time.perf_counter()

    # 1. Multi-core CPU stress
    with multiprocessing.Pool(processes=cores) as pool:
        tasks = [(i, iterations_per_core) for i in range(cores)]
        results = pool.starmap(cpu_heavy_worker, tasks)

    for res in results:
        print(
            f"  Worker {res['worker_id']:>2}: {res['elapsed_sec']}s | "
            f"Primes: {res['primes_found']} | Acc: {res['acc']}"
        )

    # 2. RAM & memory bandwidth stress
    memory_heavy_stage(size_mb=ram_mb_per_round, rounds=ram_rounds)

    total_time = time.perf_counter() - overall_start
    print(f"\nCompleted in {total_time:.2f} seconds.")


if __name__ == "__main__":
    main()
