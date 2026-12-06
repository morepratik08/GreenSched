"""Build chronological GreenSched workloads from Google's public Borg 2011 trace."""

import argparse
import csv
import gzip
import hashlib
import json
import shutil
from collections import Counter, defaultdict
from dataclasses import asdict, dataclass
from itertools import pairwise
from pathlib import Path
from statistics import median
from tempfile import NamedTemporaryFile
from urllib.request import urlopen

from environment.datacenter import DataCenter
from environment.server import Server
from schedulers.edf import EarliestDeadlineFirstScheduler
from simulation.energy_model import EnergyModel
from simulation.job_generator import generate_jobs
from simulation.renewable_model import RenewableEnergyModel
from simulation.simulator import Simulation
from simulation.trace_workload import MICROSECONDS_PER_SECOND, TraceTask, TraceWorkload


SOURCE = "https://storage.googleapis.com/clusterdata-2011-2/task_events"
SOURCE_DOCUMENTATION = "https://github.com/google/cluster-data/blob/master/ClusterData2011_2.md"
SOURCE_LICENSE = "https://creativecommons.org/licenses/by/4.0/"
SHARD_CHECKSUMS = (
    "eae977d521bc6ed5d8deef56f1e06009d41844d4eb9a7e308e610d68e1b10f18",
    "c122f250cf1f9817dc722a5b7457eb5caf122619accfada078de66d40f311501",
    "3534b71a7c6a3952f192485c4726119ff8d904fc2d7b828b8d96987db4aab767",
    "23b3df1b0e6c06d56c0cb28359635931bd0bbb7e584423537e23104580c56740",
)
SUBMIT, SCHEDULE, FINISH = "0", "1", "4"


@dataclass(frozen=True)
class Window:
    split: str
    start_us: int
    arrival_end_us: int
    observation_end_us: int


WINDOWS = tuple(
    Window(split, *(value * MICROSECONDS_PER_SECOND for value in times))
    for split, times in (
        ("train", (1800, 2700, 5400)),
        ("validation", (7200, 8100, 10800)),
        ("test", (14400, 15300, 18000)),
    )
)


@dataclass(frozen=True)
class Event:
    time_us: int
    missing_info: str
    kind: str
    scheduling_class: str
    priority: str
    cpu: str
    memory: str


def sha256(path):
    with path.open("rb") as source:
        return hashlib.file_digest(source, "sha256").hexdigest()


def get_shards(cache):
    cache.mkdir(parents=True, exist_ok=True)
    paths = []
    for index, checksum in enumerate(SHARD_CHECKSUMS):
        path = cache / f"part-{index:05d}-of-00500.csv.gz"
        if not path.exists() or sha256(path) != checksum:
            with NamedTemporaryFile(dir=cache, prefix=path.name, suffix=".part", delete=False) as output:
                partial = Path(output.name)
            try:
                with urlopen(f"{SOURCE}/{path.name}", timeout=30) as source, partial.open("wb") as output:
                    shutil.copyfileobj(source, output)
                if sha256(partial) != checksum:
                    raise ValueError(f"Downloaded shard did not match Google's checksum: {path.name}")
                partial.replace(path)
            finally:
                partial.unlink(missing_ok=True)
        paths.append(path)
    return paths


def read_windows(paths, windows=WINDOWS):
    events_by_window = {window.split: defaultdict(list) for window in windows}
    for path in paths:
        with gzip.open(path, "rt", encoding="utf-8", newline="") as source:
            for row in csv.reader(source):
                time_us = int(row[0])
                for window in windows:
                    if window.start_us <= time_us < window.observation_end_us:
                        key = int(row[2]), int(row[3])
                        event = Event(time_us, row[1], row[5], row[7], row[8], row[9], row[10])
                        events_by_window[window.split][key].append(event)
                        break
    return events_by_window


def candidate_submissions(events, window):
    return [
        event for event in events
        if event.kind == SUBMIT and event.time_us < window.arrival_end_us
        and event.scheduling_class in {"0", "1"} and event.priority in {"0", "1"}
    ]


def clean_attempt(key, events, counts):
    by_kind = defaultdict(list)
    for event in events:
        by_kind[event.kind].append(event)
    if any(len(by_kind[kind]) != 1 for kind in (SUBMIT, SCHEDULE, FINISH)):
        counts["incomplete_or_repeated_lifecycle"] += 1
        return None
    if len(events) != 3 or any(event.missing_info for event in events):
        counts["extra_or_synthesized_event"] += 1
        return None

    submitted, started, finished = (by_kind[kind][0] for kind in (SUBMIT, SCHEDULE, FINISH))
    if not submitted.time_us <= started.time_us < finished.time_us:
        counts["invalid_event_order"] += 1
        return None
    if not submitted.cpu or not submitted.memory:
        counts["missing_submit_resources"] += 1
        return None
    cpu, memory = float(submitted.cpu), float(submitted.memory)
    if not (0 <= cpu <= 1 and 0 <= memory <= 1 and cpu + memory > 0):
        counts["unsupported_resource_request"] += 1
        return None

    counts["included"] += 1
    return TraceTask(*key, submitted.time_us, started.time_us, finished.time_us, cpu, memory)


def build_workloads(events_by_window, windows=WINDOWS):
    candidates_by_split = {
        window.split: {
            key: events
            for key, events in events_by_window[window.split].items()
            if candidate_submissions(events, window)
        }
        for window in windows
    }
    collections_by_split = Counter(
        collection
        for candidates in candidates_by_split.values()
        for collection in {collection for collection, _ in candidates}
    )

    results = []
    for window in windows:
        candidates = candidates_by_split[window.split]
        counts = Counter(candidates=len(candidates))
        tasks = []
        for key, events in candidates.items():
            if collections_by_split[key[0]] > 1:
                counts["collection_overlaps_splits"] += 1
                continue
            task = clean_attempt(key, events, counts)
            if task is not None:
                tasks.append(task)
        if not tasks:
            raise ValueError(f"No clean task lifecycles retained for {window.split}")
        tasks.sort(key=lambda task: (task.submit_us, task.collection_id, task.task_index))
        results.append((TraceWorkload(
            window.split, window.start_us, window.arrival_end_us, window.observation_end_us,
            tuple(tasks),
        ), counts))
    return results


def median_gap(times):
    return median(second - first for first, second in pairwise(times)) if len(times) > 1 else None


def peak_concurrency(tasks):
    events = [(task.start_us, 1) for task in tasks] + [(task.finish_us, -1) for task in tasks]
    running = peak = 0
    for _, change in sorted(events):
        running += change
        peak = max(peak, running)
    return peak


def describe_workload(workload, counts):
    tasks = workload.tasks
    gap_us = median_gap([task.submit_us for task in tasks])
    jobs = workload.replay_jobs()
    horizon = workload.evaluation_horizon()
    replay = Simulation(
        DataCenter([Server(i) for i in range(1, 6)]), EarliestDeadlineFirstScheduler(), jobs,
        RenewableEnergyModel(constant_availability=0.5), EnergyModel(), horizon=horizon,
    ).run()
    return {
        "split": workload.split,
        "observed_arrival_window_s": [
            workload.window_start_us // MICROSECONDS_PER_SECOND,
            workload.arrival_end_us // MICROSECONDS_PER_SECOND,
        ],
        "observed_lifecycle_cutoff_s": workload.observation_end_us // MICROSECONDS_PER_SECOND,
        "filter_counts": dict(counts),
        "source_collections": len({task.collection_id for task in tasks}),
        "median_observed_gap_s": gap_us / MICROSECONDS_PER_SECOND if gap_us is not None else None,
        "simultaneous_arrival_groups": sum(count > 1 for count in Counter(task.submit_us for task in tasks).values()),
        "median_observed_schedule_to_finish_s": median(
            (task.finish_us - task.start_us) / MICROSECONDS_PER_SECOND for task in tasks
        ),
        "median_requested_cpu_fraction": median(task.cpu_fraction for task in tasks),
        "median_requested_memory_fraction": median(task.memory_fraction for task in tasks),
        "observed_peak_concurrency_of_retained_tasks": peak_concurrency(tasks),
        "replay_smoke": {
            "simulated_horizon_s": horizon,
            "offered_jobs": replay["total_jobs"],
            "completed_jobs": replay["completed_jobs"],
            "unfinished_jobs": replay["unfinished_jobs"],
            "rejected_jobs": replay["rejected_jobs"],
        },
    }


def compare_training_sample(training):
    count = min(50, len(training.tasks))
    seeded_block = training.sample_training_jobs(count, seed=42)
    synthetic = generate_jobs(count, seed=42)
    return {
        name: {
            "jobs": len(jobs),
            "median_interarrival_s": median_gap([job.arrival_time for job in jobs]),
            "median_cpu_units": median(job.cpu_required for job in jobs),
            "median_memory_gb": median(job.memory_required for job in jobs),
            "median_internal_work_at_reference_rate_s": median(job._work_required for job in jobs),
        }
        for name, jobs in (("trace_training_block", seeded_block), ("original_synthetic", synthetic))
    }


def write_json(path, data):
    path.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=Path("results/borg_workloads"))
    parser.add_argument("--cache", type=Path, help="Directory for the four verified public source shards")
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)
    sources = get_shards(args.cache or args.output / "source")
    windows = build_workloads(read_windows(sources))
    for workload, _ in windows:
        write_json(args.output / f"{workload.split}.json", asdict(workload))

    write_json(args.output / "workload_summary.json", {
        "dataset": "Google Borg ClusterData2011, one cell from May 2011",
        "documentation": SOURCE_DOCUMENTATION,
        "license": SOURCE_LICENSE,
        "source_shards": [
            {"url": f"{SOURCE}/{path.name}", "sha256": checksum}
            for path, checksum in zip(sources, SHARD_CHECKSUMS)
        ],
        "windows": [describe_workload(workload, counts) for workload, counts in windows],
        "training_sample_comparison_seed_42": compare_training_sample(windows[0][0]),
    })
    print("Wrote " + ", ".join(f"{len(workload.tasks)} {workload.split}" for workload, _ in windows)
          + f" tasks to {args.output}")


if __name__ == "__main__":
    main()
