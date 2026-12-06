import csv
import gzip
import json
from dataclasses import asdict, replace

import pytest

from evaluation.borg_workloads import Window, build_workloads, read_windows
from simulation.trace_workload import TraceTask, TraceWorkload


def test_import_uses_complete_lifecycles_and_keeps_collections_out_of_other_splits(tmp_path):
    train = Window("train", 1, 100, 200)
    test = Window("test", 201, 300, 400)

    def event(time, collection, task, kind, *, missing="", priority="0"):
        return [time, missing, collection, task, 1, kind, "", "0", priority, "0.25", "0.5"]

    rows = [
        event(3, 1, 0, "0"), event(3, 1, 0, "1"), event(150, 1, 0, "4"),
        event(4, 2, 0, "0"), event(5, 2, 0, "1"),
        event(6, 3, 0, "0"), event(7, 3, 0, "1", missing="2"), event(8, 3, 0, "4"),
        event(9, 4, 0, "0"), event(10, 4, 0, "1"), event(11, 4, 0, "4"),
        event(203, 4, 1, "0"), event(204, 4, 1, "1"), event(205, 4, 1, "4"),
        event(206, 5, 0, "0"), event(207, 5, 0, "1"), event(208, 5, 0, "4"),
        event(210, 6, 0, "0", priority="9"), event(211, 6, 0, "1"), event(212, 6, 0, "4"),
    ]
    path = tmp_path / "events.csv.gz"
    with gzip.open(path, "wt", encoding="utf-8", newline="") as output:
        csv.writer(output).writerows(rows)

    windows = (train, test)
    (training, train_counts), (testing, test_counts) = build_workloads(read_windows([path], windows), windows)

    assert [task.collection_id for task in training.tasks] == [1]
    assert [task.collection_id for task in testing.tasks] == [5]
    assert training.tasks[0].finish_us == 150
    assert train_counts == {
        "candidates": 4, "included": 1, "collection_overlaps_splits": 1,
        "incomplete_or_repeated_lifecycle": 1, "extra_or_synthesized_event": 1,
    }
    assert test_counts == {"candidates": 2, "included": 1, "collection_overlaps_splits": 1}


def test_replay_and_training_blocks_preserve_arrivals_and_keep_work_hidden(tmp_path):
    scale = 1_000_000
    tasks = (
        TraceTask(1, 0, 10 * scale, 20 * scale, 35 * scale, 0.2, 0.1),
        TraceTask(1, 1, 10 * scale, 30 * scale, 55 * scale, 0.4, 0.5),
        TraceTask(2, 0, 20 * scale, 25 * scale, 30 * scale, 0.1, 0.3),
    )
    workload = TraceWorkload("train", 5 * scale, 25 * scale, 60 * scale, tasks)
    path = tmp_path / "train.json"
    path.write_text(json.dumps(asdict(workload)), encoding="utf-8")
    loaded = TraceWorkload.load(path)
    assert loaded == workload

    jobs = loaded.replay_jobs(seed=7)
    assert [job.arrival_time for job in jobs] == [1, 1, 3]
    assert [job._work_required for job in jobs] == [3, 5, 1]
    assert [job.cpu_required for job in jobs] == [20, 40, 10]
    assert jobs[1].memory_required == 8
    assert all(not hasattr(job.scheduler_request(), "_work_required") for job in jobs)

    different_duration = replace(loaded, tasks=(replace(tasks[0], finish_us=40 * scale), *tasks[1:]))
    assert [job.deadline for job in jobs] == [job.deadline for job in different_duration.replay_jobs(seed=7)]
    sampled = loaded.sample_training_jobs(2, seed=7)
    assert sampled[0].arrival_time == 0
    assert [job.cpu_required for job in sampled] == [40, 10]
    assert sampled[1].arrival_time == 2
    with pytest.raises(ValueError, match="Only the training window"):
        replace(loaded, split="test").sample_training_jobs(2, seed=7)
