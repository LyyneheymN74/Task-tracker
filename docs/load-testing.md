# Local API load-test baseline

## Decision

Defer connection pooling for now. The measured workload completed without
reported request errors, and readiness succeeded afterward. Five concurrent
workers left little CPU headroom on this VM.

These results do not isolate database connection setup or demonstrate the
benefit of pooling. No production throughput or latency target has been set.
Keep the current connection-per-operation implementation until a concrete
requirement or further profiling justifies a pooling experiment.

## Environment and scope

- Date: 2026-12-06.
- Application revision: a5d0aef.
- Ubuntu 24.04 VMware VM with 2 CPUs and 3.8 GiB RAM.
- Host API: http://127.0.0.1:8000, served by Uvicorn through systemd.
- The service command has no explicit --workers option.
- PostgreSQL 16; the task table contained two existing tasks.
- hey package: 0.1.4-2ubuntu0.24.04.3.
- Load generator, API, and PostgreSQL shared the same VM.
- Existing application and access logging remained enabled.
- All load-test requests were read-only. No task records were modified.
- Nginx, the Docker API, and external network latency were outside this test.

## Initial samples

Each endpoint received 200 requests with concurrency 1 and a five-second
request timeout.

| Endpoint | Average latency | p95 latency | Requests/sec |
|---|---:|---:|---:|
| /health | 0.6 ms | 0.8 ms | 1771.34 |
| /ready | 8.2 ms | 10.2 ms | 121.38 |
| /tasks?limit=20 | 8.9 ms | 10.6 ms | 112.80 |

All samples returned 200 successful responses. The health sample lasted
only 0.113 seconds, so its throughput is preliminary.

The similar readiness and task-list timings suggest shared database work
is significant. They do not separately measure connection setup and queries.

## Ten-second task-list runs

Target: GET /tasks?limit=20. Request timeout: five seconds.

| Concurrency | Run | HTTP 200 responses | Requests/sec | Average | p95 | p99 |
|---:|---:|---:|---:|---:|---:|---:|
| 1 | 1 | 1182 | 118.17 | 8.5 ms | 10.3 ms | 12.3 ms |
| 5 | 1 | 2017 | 201.25 | 24.8 ms | 33.6 ms | 39.8 ms |
| 5 | 2 | 1926 | 192.41 | 26.0 ms | 35.8 ms | 44.0 ms |

No non-200 responses or request errors were reported.

## CPU observations

During the five-worker repeat, one-second vmstat samples showed:

- CPU idle time of 4-7%, approximately 95% busy.
- User CPU of 61-65% and system CPU of 30-34%.
- No reported swap activity, I/O wait, or steal time.
- CPU idle time returning to 99-100% after the run.
- A successful readiness response after the run.

The first vmstat row was excluded because it reports averages since boot.
These measurements cover the entire VM, not individual processes.

## Reproduction

Run from a VM with the host API and PostgreSQL available:

```bash
hey -n 200 -c 1 -t 5 "http://127.0.0.1:8000/health"
hey -n 200 -c 1 -t 5 "http://127.0.0.1:8000/ready"
hey -n 200 -c 1 -t 5 "http://127.0.0.1:8000/tasks?limit=20"

hey -z 10s -c 1 -t 5 "http://127.0.0.1:8000/tasks?limit=20"
hey -z 10s -c 5 -t 5 "http://127.0.0.1:8000/tasks?limit=20"
```

For the monitored repeat, start vmstat immediately before hey:

```bash
vmstat -t 1 13 > /tmp/task-tracker-vmstat.txt &
cpu_monitor_pid=$!
hey -z 10s -c 5 -t 5 "http://127.0.0.1:8000/tasks?limit=20"
wait "$cpu_monitor_pid"
cat /tmp/task-tracker-vmstat.txt
```

Original saved outputs are retained locally under
~/task-tracker-load.4Vsv98/, outside the repository.

## Additional repeat

An additional five-worker, ten-second run during documentation returned
2010 HTTP 200 responses with no reported errors. Throughput was 200.59
requests/sec, average latency 24.9 ms, p95 34.4 ms, and p99 41.5 ms.

CPU idle time during that run was 6-7%, with no reported swap activity,
I/O wait, or steal time. Idle time returned to 97-100% afterward.
The earlier CPU observations describe run 2.

This additional sample is consistent with the previous five-worker runs
and does not change the pooling decision.

## Limits and follow-up criteria

This was a short local baseline with two rows, read-only requests, and at
most five concurrent workers. It does not establish production capacity,
long-running stability, write performance, or performance with larger data.

Before considering pooling, define expected traffic and acceptable latency
and error rates. If representative tests miss those targets, profile
connection setup and query costs, then compare a bounded pool against this
baseline under the same conditions. Include recovery and connection-limit
behavior in that comparison.
