# Items, part 1 of 4: sets 1 to 10

Read [INSTRUCTIONS.md](INSTRUCTIONS.md) first. Write the labels into [labels.csv](labels.csv), not into this file. The claims come from a language model, from the documents, or were changed by a program.

## Set 1

**Question:** For how long does a forward-only instance buffer samples while its receiver is offline?

Passage 1 (`prom/storage#3`):

~~~~text
Storage > Local storage > On-disk layout

Ingested samples are grouped into two-hour blocks. Each block consists of a directory that 
contains a chunks subdirectory with all the time series samples for that time window, 
a metadata file,  and an index file (which maps metric names and labels to the time series 
in the chunks directory). The samples in the chunks directory are organized into one 
or more segment files, each up to 512 MB by default. When series are deleted via the API, 
the deletion records are stored in separate tombstone files rather than being immediately 
removed from the chunk segments.

The current block for incoming samples is kept in memory and is not fully
persisted. It is secured against crashes by a write-ahead log (WAL) that can be
replayed when the Prometheus server restarts. Write-ahead log files are stored
in the `wal` directory in 128MB segments. These files contain raw data that
has not yet been compacted; thus they are significantly larger than regular block
files. Prometheus will retain a minimum of three write-ahead log files.
High-traffic servers may retain more than three WAL files in order to keep at
least two hours of raw data.
~~~~

Passage 2 (`prom/configuration/unit_testing_rules#15`):

~~~~text
Unit testing for rules > Example > `test.yml`

                      job: prometheus
                  exp_annotations:
                      summary: "Instance localhost:9090 down"
                      description: "localhost:9090 of job prometheus has been down for more than 5
                      minutes."
      # Unit tests for promql expressions.
      promql_expr_test:
          # Unit test 1.
          - expr: go_goroutines > 5
            eval_time: 4m
            exp_samples:
                # Sample 1.
                - labels: 'go_goroutines{job="prometheus",instance="localhost:9090"}'
                  value: 50
                # Sample 2.
                - labels: 'go_goroutines{job="node_exporter",instance="localhost:9100"}'
                  value: 50
```
~~~~

Passage 3 (`prom/querying/examples#3`):

~~~~text
Query examples > Using functions, operators, etc.

Return the per-second rate for all time series with the `http_requests_total`
metric name, as measured over the last 5 minutes:

    rate(http_requests_total[5m])

Assuming that the `http_requests_total` time series all have the labels `job`
(fanout by job name) and `instance` (fanout by instance of the job), we might
want to sum over the rate of all instances, so we get fewer output time series,
but still preserve the `job` dimension:

    sum by (job) (
      rate(http_requests_total[5m])
    )

If we have two different metrics with the same dimensional labels, we can apply
binary operators to them and elements on both sides with the same label set
will get matched and propagated to the output. For example, this expression
returns the unused memory in MiB for every instance (on a fictional cluster
scheduler exposing these metrics about the instances it runs):

    (instance_memory_limit_bytes - instance_memory_usage_bytes) / 1024 / 1024

The same expression, but summed by application, could be written like this:

    sum by (app, proc) (
      instance_memory_limit_bytes - instance_memory_usage_bytes
    ) / 1024 / 1024
~~~~

Passage 4 (`prom/querying/examples#2`):

~~~~text
Query examples > Subquery

Return the 5-minute [rate](./functions.md#rate) of the `http_requests_total` metric for the past 30
minutes, with a resolution of 1 minute.

    rate(http_requests_total[5m])[30m:1m]

This is an example of a nested subquery. The subquery for the `deriv` function uses the default
resolution. Note that using subqueries unnecessarily is unwise.

    max_over_time(deriv(rate(distance_covered_total[5s])[30s:5s])[10m:])
~~~~

**Claims to label:**

- **i001**: Write-ahead log files are stored in the `wal` directory in 128MB segments.

- **i002**: Note that using subqueries unnecessarily is not unwise.

- **i003**: The samples in the chunks directory are organized into one or more segment files, each up to 512 MB by default.

- **i004**: The current block for incoming samples is kept in memory and is not fully persisted.

## Set 2

**Question:** If several selectors are passed when pulling series from another server, is a series returned when it matches only one of them?

Passage 1 (`prom/federation#5`):

~~~~text
Federation > Configuring federation

On any given Prometheus server, the `/federate` endpoint allows retrieving the
current value for a selected set of time series in that server. At least one
`match[]` URL parameter must be specified to select the series to expose. Each
`match[]` argument needs to specify an
[instant vector selector](querying/basics.md#instant-vector-selectors) like
`up` or `{job="api-server"}`. If multiple `match[]` parameters are provided,
the union of all matched series is selected.

To federate metrics from one server to another, configure your destination
Prometheus server to scrape from the `/federate` endpoint of a source server,
while also enabling the `honor_labels` scrape option (to not overwrite any
labels exposed by the source server) and passing in the desired `match[]`
parameters. For example, the following `scrape_configs` federates any series
with the label `job="prometheus"` or a metric name starting with `job:` from
the Prometheus servers at `source-prometheus-{1,2,3}:9090` into the scraping
Prometheus:
~~~~

Passage 2 (`prom/querying/examples#1`):

~~~~text
Query examples > Simple time series selection

Return all time series with the metric `http_requests_total`:

    http_requests_total

Return all time series with the metric `http_requests_total` and the given
`job` and `handler` labels:

    http_requests_total{job="apiserver", handler="/api/comments"}

Return a whole range of time (in this case 5 minutes up to the query time)
for the same vector, making it a [range vector](../basics/#range-vector-selectors):

    http_requests_total{job="apiserver", handler="/api/comments"}[5m]

Note that an expression resulting in a range vector cannot be graphed directly,
but viewed in the tabular ("Console") view of the expression browser.

Using [regular expressions](./basics.md#regular-expressions), you could select time series only for
jobs whose
name match a certain pattern, in this case, all jobs that end with `server`:

    http_requests_total{job=~".*server"}

To select all HTTP status codes except 4xx ones, you could run:

    http_requests_total{status!~"4.."}
~~~~

Passage 3 (`prom/federation#1`):

~~~~text
Federation

Federation allows a Prometheus server to scrape selected time series from
another Prometheus server.

_Note about native histograms: To scrape native histograms via federation, the
scraping Prometheus server needs to set `scrape_native_histograms: true` in its
scrape config, implying that the protobuf format is used for scraping. Should
the federated metrics contain a mix of different sample types (floats of any
flavor, counter histograms, or gauge histograms) for the same metric name, the
federation payload will contain multiple metric families with the same name
(but different types – for technical reasons, float samples are always federated
as `untyped`, while histogram samples are federated with their full type
information). Technically, this violates the rules of the protobuf exposition
format, but Prometheus is nevertheless able to ingest all metrics correctly._
~~~~

Passage 4 (`prom/configuration/unit_testing_rules#5`):

~~~~text
Unit testing for rules > Test file format > `<series>`

```yaml
# This follows the usual series notation '<metric name>{<label name>=<label value>, ...}'
# Examples:
#      series_name{label1="value1", label2="value2"}
#      go_goroutines{job="prometheus", instance="localhost:9090"}
series: <string>

# This uses expanding notation.
# Expanding notation:
#     'a+bxn' becomes 'a a+b a+(2*b) a+(3*b) … a+(n*b)'
#     Read this as series starts at a, then n further samples incrementing by b.
#     'a-bxn' becomes 'a a-b a-(2*b) a-(3*b) … a-(n*b)'
#     Read this as series starts at a, then n further samples decrementing by b (or incrementing by
negative b).
#     'axn' becomes 'a a a … a' (a n+1 times) - it's a shorthand for 'a+0xn'
# There are special values to indicate missing and stale samples:
#     '_' represents a missing sample from scrape
#     'stale' indicates a stale sample
# Examples:
#     1. '-2+4x3' becomes '-2 2 6 10' - series starts at -2, then 3 further samples incrementing by
4.
#     2. ' 1-2x4' becomes '1 -1 -3 -5 -7' - series starts at 1, then 4 further samples decrementing
by 2.
~~~~

**Claims to label:**

- **i005**: No, a series is returned when it matches only one of the selectors.

- **i006**: If the age-based limit is set to a higher value than the byte-based limit, the age-based limit will win.

- **i007**: On any given Prometheus server, the `/federate` endpoint allows retrieving the current value for a selected set of time series in that server.

- **i008**: Yes, when several selectors are passed when pulling series from another server, a series is returned when it matches only one of them.

## Set 3

**Question:** Which flag starts Prometheus in agent mode, and on which port is its web UI?

Passage 1 (`prom/prometheus_agent#7`):

~~~~text
Prometheus Agent Mode > Prometheus Agent Mode > How to Use Agent Mode in Detail

flag's help string. "Use with server mode only" means it's only for server mode. If you don't see
any mention like this, it means the flag is shared.

The Agent mode accepts the same scrape configuration with the same discovery options and remote
write options. It also exposes a web UI on port 9095 with disabled query capabilities but shows
build info, configuration, targets, and service discovery information as in a normal Prometheus
server.
~~~~

Passage 2 (`prom/prometheus_agent#6`):

~~~~text
Prometheus Agent Mode > Prometheus Agent Mode > How to Use Agent Mode in Detail

If you show the help output of Prometheus (--help flag), you should see more or less the following:

```
usage: prometheus [<flags>]

The Prometheus monitoring server

Flags:
  -h, --help                     Show context-sensitive help (also try --help-long and --help-man).
      (... other flags)
      --storage.tsdb.path="data/"
                                 Base path for metrics storage. Use with server mode only.
      --storage.agent.path="data-agent/"
                                 Base path for metrics storage. Use with agent mode only.
      (... other flags)
      --[no-]agent               Run Prometheus in 'Agent mode'.
```

Use the `--agent` flag to run Prometheus in the Agent mode. The rest of the flags are either for
both server and Agent or only for a specific mode. You can see which flag is for which mode by
checking the last sentence of a flag's help string. "Use with server mode only" means it's only for
server mode. If you don't see any mention like this, it means the flag is shared.
~~~~

Passage 3 (`prom/prometheus_agent#1`):

~~~~text
Prometheus Agent Mode > Prometheus Agent Mode

The Prometheus Agent is an operational mode built into the Prometheus binary with the same scraping
APIs, semantics, configuration, and discovery mechanism; this agent mode disables some of
Prometheus' usual features(TSDB, alerting, and rule evaluations) and optimizes the binary for
scraping and remote writing to remote locations.

The Prometheus Remote Write protocol forwards(streams) all or a subset of metrics collected by
Prometheus to a remote location; you can configure Prometheus to forward some metrics (if you want,
with all metadata and exemplars!) to one or more locations that support the Remote Write API.
~~~~

Passage 4 (`prom/prometheus_agent#3`):

~~~~text
Prometheus Agent Mode > Prometheus Agent Mode

This enables the separation of concerns, which is useful when different teams manage applications
than the observability or monitoring pipelines.

The Agent mode optimizes Prometheus for the remote write use case. It disables querying, alerting,
and local storage and replaces it with a customized TSDB WAL. Everything else stays the same:
scraping logic, service discovery, and related configuration. It can be used as a drop-in
replacement for Prometheus if you want to just forward your data to a remote Prometheus server or
any other Remote-Write-compliant project.

In essence, it looks like this:
![Prometheus Agent Remote Write](./images/prometheus_agent.png)
~~~~

**Claims to label:**

- **i009**: The Agent mode accepts the same scrape configuration with the same discovery options and remote write options.

- **i010**: Prometheus starts in agent mode with the flag '--agent' and its web UI is accessible on the default port 8080.

- **i011**: Everything else stays the same: scraping logic, service discovery, and related configuration.

- **i012**: If you don't see any mention like this, it means the flag is not shared.

## Set 4

**Question:** For how long does Prometheus keep samples if no retention flag is set?

Passage 1 (`prom/storage#9`):

~~~~text
Storage > Local storage > Operational aspects

data, you can expect the WAL size to be halved with little extra
  CPU load. This flag was introduced in 2.11.0 and enabled by default in 2.20.0.

  Note that once enabled, downgrading Prometheus to a version below 2.11.0 will
  require deleting the WAL.

Prometheus stores an average of only 1-2 bytes per sample. Thus, to plan the
capacity of a Prometheus server, you can use the rough formula:

```
needed_disk_space = retention_time_seconds * ingested_samples_per_second * bytes_per_sample
```

To lower the rate of ingested samples, you can either reduce the number of
time series you scrape (fewer targets or fewer series per target), or you
can increase the scrape interval. However, reducing the number of series is
likely more effective, due to compression of samples within a series.
~~~~

Passage 2 (`prom/storage#3`):

~~~~text
Storage > Local storage > On-disk layout

Ingested samples are grouped into two-hour blocks. Each block consists of a directory that 
contains a chunks subdirectory with all the time series samples for that time window, 
a metadata file,  and an index file (which maps metric names and labels to the time series 
in the chunks directory). The samples in the chunks directory are organized into one 
or more segment files, each up to 512 MB by default. When series are deleted via the API, 
the deletion records are stored in separate tombstone files rather than being immediately 
removed from the chunk segments.

The current block for incoming samples is kept in memory and is not fully
persisted. It is secured against crashes by a write-ahead log (WAL) that can be
replayed when the Prometheus server restarts. Write-ahead log files are stored
in the `wal` directory in 128MB segments. These files contain raw data that
has not yet been compacted; thus they are significantly larger than regular block
files. Prometheus will retain a minimum of three write-ahead log files.
High-traffic servers may retain more than three WAL files in order to keep at
least two hours of raw data.
~~~~

Passage 3 (`prom/storage#8`):

~~~~text
Storage > Local storage > Operational aspects

- `--storage.tsdb.path`: Where Prometheus writes its database. Defaults to `data/`.
- `--storage.tsdb.retention.time`: How long to retain samples in storage. If neither
  this flag nor `storage.tsdb.retention.size` is set, the retention time defaults to
  `15d`. Supported units: y, w, d, h, m, s, ms.
- `--storage.tsdb.retention.size`: The maximum number of bytes of storage blocks to retain.
  The oldest data will be removed first. Defaults to `0` or disabled. Units supported:
  B, KB, MB, GB, TB, PB, EB. Ex: "512MB". Based on powers-of-2, so 1KB is 1024B. Only
  the persistent blocks are deleted to honor this retention although WAL and m-mapped
  chunks are counted in the total size. So the minimum requirement for the disk is the
  peak space taken by the `wal` (the WAL and Checkpoint) and `chunks_head`
  (m-mapped Head chunks) directory combined (peaks every 2 hours).
- `--storage.tsdb.wal-compression`: Enables compression of the write-ahead log (WAL).
  Depending on your data, you can expect the WAL size to be halved with little extra
  CPU load. This flag was introduced in 2.11.0 and enabled by default in 2.20.0.
~~~~

Passage 4 (`prom/storage#12`):

~~~~text
Storage > Local storage > Right-Sizing Retention Size

If you are utilizing `storage.tsdb.retention.size` to set a size limit, you
will want to consider the right size for this value relative to the storage you
have allocated for Prometheus. It is wise to reduce the retention size to provide
a buffer, ensuring that older entries will be removed before the allocated storage
for Prometheus becomes full.

At present, we recommend setting the retention size to, at most, 80-85% of your
allocated Prometheus disk space. The remaining 15-20% buffer covers the temporary
extra space required by in-progress compactions (see [Compaction](#compaction)),
which keep both the source blocks and the newly compacted block on disk at the
same time before the old blocks are removed.
~~~~

**Claims to label:**

- **i013**: Note that once enabled, downgrading Prometheus to a version below 2.11.0 will require deleting the WAL.

- **i014**: Depending on your data, you can not expect the WAL size to be halved with little extra CPU load.

- **i015**: Each block consists of a directory that contains a chunks subdirectory with all the time series samples for that time window, a metadata file, and an index file (which maps metric names and labels to the time series in the chunks directory).

- **i016**: If no retention flag is set for Prometheus, it will keep samples indefinitely.

## Set 5

**Question:** Which parts that find targets automatically are covered by the promise not to break within a major version?

Passage 1 (`prom/http_sd#4`):

~~~~text
Writing HTTP service discovery > Requirements of HTTP SD endpoints

must be UTF-8 formatted.
If no targets should be transmitted, HTTP 200 must also be emitted, with
an empty list `[]`. Target lists are unordered.

Prometheus caches target lists. If an error occurs while fetching an updated
targets list, Prometheus keeps using the current targets list. The targets list
is not saved across restart. The `prometheus_sd_refresh_failures_total` counter
metric tracks the number of refresh failures and the `prometheus_sd_refresh_duration_seconds`
summary can be used to track HTTP SD refresh attempts or performance. These metrics are
removed on Prometheus configuration reload once no HTTP SD configuration updates them,
for example when the scrape job is removed.

The whole list of targets must be returned on every scrape. There is no support
for incremental updates. A Prometheus instance does not send its hostname and it
is not possible for a SD endpoint to know if the SD requests is the first one
after a restart or not.
~~~~

Passage 2 (`prom/configuration/alerting_rules#3`):

~~~~text
Alerting rules > Defining alerting rules

that are active, but not firing yet, are in the pending state.
Alerting rules without the `for` clause will become active on the first evaluation.

There is also an optional `keep_firing_for` clause that tells Prometheus to keep
this alert firing for the specified duration after the firing condition was last met.
This can be used to prevent situations such as flapping alerts, false resolutions
due to lack of data loss, etc. Alerting rules without the `keep_firing_for` clause
will deactivate on the first evaluation where the condition is not met (assuming
any optional `for` duration described above has been satisfied).

The `labels` clause allows specifying a set of additional labels to be attached
to the alert. Any existing conflicting labels will be overwritten. The label
values can be templated. Reserved metric schema labels (`__name__`, `__type__`,
`__unit__`) are stripped from alerts, while `__type__` and `__unit__` are
stripped from the synthetic `ALERTS` and `ALERTS_FOR_STATE` series.
~~~~

Passage 3 (`prom/stability#1`):

~~~~text
API stability guarantees

Prometheus promises API stability within a major version, and strives to avoid
breaking changes for key features. Some features, which are cosmetic, still
under development, or depend on 3rd party services, are not covered by this.

Things considered stable for 3.x:

* The query language and data model
* Alerting and recording rules
* The ingestion exposition format
* v1 HTTP API (used by dashboards and UIs), excluding endpoints explicitly marked as experimental
* Configuration file format (minus the service discovery remote read/write, see below)
* Rule/alert file format
* Console template syntax and semantics
* Remote write sending, per the [1.0
specification](https://prometheus.io/docs/concepts/remote_write_spec/) and receiving
* Agent mode
* OTLP receiver endpoint

Things considered unstable for 3.x:
~~~~

Passage 4 (`prom/getting_started#10`):

~~~~text
Getting started > Configure Prometheus to monitor the sample targets

Now we will configure Prometheus to scrape these new targets. Let's group all
three endpoints into one job called `node`. We will imagine that the
first two endpoints are production targets, while the third one represents a
canary instance. To model this in Prometheus, we can add several groups of
endpoints to a single job, adding extra labels to each group of targets. In
this example, we will add the `group="production"` label to the first group of
targets, while adding `group="canary"` to the second.

To achieve this, add the following job definition to the `scrape_configs`
section in your `prometheus.yml` and restart your Prometheus instance:

```yaml
scrape_configs:
  - job_name:       'node'

    # Override the global default and scrape targets from this job every 5 seconds.
    scrape_interval: 5s

    static_configs:
      - targets: ['localhost:8080', 'localhost:8081']
        labels:
          group: 'production'

      - targets: ['localhost:8082']
        labels:
          group: 'canary'
```
~~~~

**Claims to label:**

- **i017**: Let's group all three endpoints into one job called `ALERTS_FOR_STATE`.

- **i018**: To model this in Prometheus, we can add several groups of endpoints to a single job, adding extra labels to each group of targets.

- **i019**: The parts that find targets automatically are covered by the promise not to break within a major version.

- **i020**: If no targets should be transmitted, HTTP 400 must also be emitted, with an empty list `[]`.

## Set 6

**Question:** What does the for clause of an alerting rule do?

Passage 1 (`prom/configuration/alerting_rules#3`):

~~~~text
Alerting rules > Defining alerting rules

that are active, but not firing yet, are in the pending state.
Alerting rules without the `for` clause will become active on the first evaluation.

There is also an optional `keep_firing_for` clause that tells Prometheus to keep
this alert firing for the specified duration after the firing condition was last met.
This can be used to prevent situations such as flapping alerts, false resolutions
due to lack of data loss, etc. Alerting rules without the `keep_firing_for` clause
will deactivate on the first evaluation where the condition is not met (assuming
any optional `for` duration described above has been satisfied).

The `labels` clause allows specifying a set of additional labels to be attached
to the alert. Any existing conflicting labels will be overwritten. The label
values can be templated. Reserved metric schema labels (`__name__`, `__type__`,
`__unit__`) are stripped from alerts, while `__type__` and `__unit__` are
stripped from the synthetic `ALERTS` and `ALERTS_FOR_STATE` series.
~~~~

Passage 2 (`prom/configuration/alerting_rules#2`):

~~~~text
Alerting rules > Defining alerting rules

Alerting rules are configured in Prometheus in the same way as [recording
rules](recording_rules.md).

An example rules file with an alert would be:

```yaml
groups:
- name: example
  labels:
    team: myteam
  rules:
  - alert: HighRequestLatency
    expr: job:request_latency_seconds:mean5m{job="myjob"} > 0.5
    for: 10m
    keep_firing_for: 5m
    labels:
      severity: page
    annotations:
      summary: High request latency
```

The optional `for` clause causes Prometheus to wait for a certain duration
between first encountering a new expression output vector element and counting
an alert as firing for this element. In this case, Prometheus will check that
the alert continues to be active during each evaluation for 10 minutes before
firing the alert. Elements that are active, but not firing yet, are in the pending state.
Alerting rules without the `for` clause will become active on the first evaluation.
~~~~

Passage 3 (`prom/configuration/alerting_rules#4`):

~~~~text
Alerting rules > Defining alerting rules

are stripped from alerts, while `__type__` and `__unit__` are
stripped from the synthetic `ALERTS` and `ALERTS_FOR_STATE` series.

The `annotations` clause specifies a set of informational labels that can be used to store longer
additional information such as alert descriptions or runbook links. The annotation values can be
templated.
~~~~

Passage 4 (`prom/configuration/alerting_rules#1`):

~~~~text
Alerting rules

Alerting rules allow you to define alert conditions based on Prometheus
expression language expressions and to send notifications about firing alerts
to an external service. Whenever the alert expression results in one or more
vector elements at a given point in time, the alert counts as active for these
elements' label sets.
~~~~

**Claims to label:**

- **i021**: The label values can not be templated.

- **i022**: The for clause of an alerting rule specifies the conditions that must be met for the rule to trigger.

- **i023**: There is also an optional `keep_firing_for` clause that tells Prometheus to keep this alert firing for the specified duration after the firing condition was last met.

- **i024**: The for clause causes Prometheus to wait for a certain duration between first encountering a new expression output vector element and counting an alert as firing for this element.

## Set 7

**Question:** If I limit storage by age and by bytes at once, which limit wins?

Passage 1 (`prom/storage#9`):

~~~~text
Storage > Local storage > Operational aspects

data, you can expect the WAL size to be halved with little extra
  CPU load. This flag was introduced in 2.11.0 and enabled by default in 2.20.0.

  Note that once enabled, downgrading Prometheus to a version below 2.11.0 will
  require deleting the WAL.

Prometheus stores an average of only 1-2 bytes per sample. Thus, to plan the
capacity of a Prometheus server, you can use the rough formula:

```
needed_disk_space = retention_time_seconds * ingested_samples_per_second * bytes_per_sample
```

To lower the rate of ingested samples, you can either reduce the number of
time series you scrape (fewer targets or fewer series per target), or you
can increase the scrape interval. However, reducing the number of series is
likely more effective, due to compression of samples within a series.
~~~~

Passage 2 (`prom/storage#4`):

~~~~text
Storage > Local storage > On-disk layout

a minimum of three write-ahead log files.
High-traffic servers may retain more than three WAL files in order to keep at
least two hours of raw data.

A Prometheus server's data directory looks something like this:

```
./data
├── 01BKGV7JBM69T2G1BGBGM6KB12
│   └── meta.json
├── 01BKGTZQ1SYQJTR4PB43C8PD98
│   ├── chunks
│   │   └── 000001
│   ├── tombstones
│   ├── index
│   └── meta.json
├── 01BKGTZQ1HHWHV8FBJXW1Y3W0K
│   └── meta.json
├── 01BKGV7JC0RY8A6MACW02A2PJD
│   ├── chunks
│   │   └── 000001
│   ├── tombstones
│   ├── index
│   └── meta.json
├── chunks_head
│   └── 000001
└── wal
    ├── 000000002
    └── checkpoint.00000001
        └── 00000000
```

Note that a limitation of local storage is that it is not clustered or
replicated. Thus, it is not arbitrarily scalable or durable in the face of
drive or node outages and should be managed like any other single node
database. With proper architecture, it is possible to retain years of
data in local storage.
~~~~

Passage 3 (`prom/storage#8`):

~~~~text
Storage > Local storage > Operational aspects

- `--storage.tsdb.path`: Where Prometheus writes its database. Defaults to `data/`.
- `--storage.tsdb.retention.time`: How long to retain samples in storage. If neither
  this flag nor `storage.tsdb.retention.size` is set, the retention time defaults to
  `15d`. Supported units: y, w, d, h, m, s, ms.
- `--storage.tsdb.retention.size`: The maximum number of bytes of storage blocks to retain.
  The oldest data will be removed first. Defaults to `0` or disabled. Units supported:
  B, KB, MB, GB, TB, PB, EB. Ex: "512MB". Based on powers-of-2, so 1KB is 1024B. Only
  the persistent blocks are deleted to honor this retention although WAL and m-mapped
  chunks are counted in the total size. So the minimum requirement for the disk is the
  peak space taken by the `wal` (the WAL and Checkpoint) and `chunks_head`
  (m-mapped Head chunks) directory combined (peaks every 2 hours).
- `--storage.tsdb.wal-compression`: Enables compression of the write-ahead log (WAL).
  Depending on your data, you can expect the WAL size to be halved with little extra
  CPU load. This flag was introduced in 2.11.0 and enabled by default in 2.20.0.
~~~~

Passage 4 (`prom/storage#6`):

~~~~text
Storage > Local storage > Compaction

The initial two-hour blocks are eventually compacted into longer blocks in the background.

Compaction will create larger blocks containing data spanning up to 10% of the retention time,
or 31 days, whichever is smaller. Because both the source blocks and the new compacted block
must coexist on disk, on-disk size can briefly exceed `storage.tsdb.retention.size`; the
excess is released when the next retention cleanup removes the source blocks.
~~~~

**Claims to label:**

- **i025**: Conversely, if the byte-based limit is set to a higher value than the age-based limit, the byte-based limit will win.

- **i026**: `--storage.tsdb.wal-compression`: How long to retain samples in storage.

- **i027**: To lower the rate of ingested samples, you can either reduce the number of time series you scrape (fewer targets or fewer series per target), or you can increase the scrape interval.

- **i028**: The oldest data will be removed first.

## Set 8

**Question:** What happens if a rule group is still being evaluated when its next evaluation is due?

Passage 1 (`prom/configuration/recording_rules#10`):

~~~~text
Defining recording rules > Failed rule evaluations due to slow evaluation

If a rule group hasn't finished evaluating before its next evaluation is supposed to start (as
defined by the `evaluation_interval`), the next evaluation will be skipped. Subsequent evaluations
of the rule group will continue to be skipped until the initial evaluation either completes or times
out. When this happens, there will be a gap in the metric produced by the recording rule. The
`rule_group_iterations_missed_total` metric will be incremented for each missed iteration of the
rule group.
~~~~

Passage 2 (`prom/configuration/alerting_rules#3`):

~~~~text
Alerting rules > Defining alerting rules

that are active, but not firing yet, are in the pending state.
Alerting rules without the `for` clause will become active on the first evaluation.

There is also an optional `keep_firing_for` clause that tells Prometheus to keep
this alert firing for the specified duration after the firing condition was last met.
This can be used to prevent situations such as flapping alerts, false resolutions
due to lack of data loss, etc. Alerting rules without the `keep_firing_for` clause
will deactivate on the first evaluation where the condition is not met (assuming
any optional `for` duration described above has been satisfied).

The `labels` clause allows specifying a set of additional labels to be attached
to the alert. Any existing conflicting labels will be overwritten. The label
values can be templated. Reserved metric schema labels (`__name__`, `__type__`,
`__unit__`) are stripped from alerts, while `__type__` and `__unit__` are
stripped from the synthetic `ALERTS` and `ALERTS_FOR_STATE` series.
~~~~

Passage 3 (`prom/configuration/recording_rules#8`):

~~~~text
Defining recording rules > Limiting alerts and series

A limit for alerts produced by alerting rules and series produced recording rules
can be configured per-group. When the limit is exceeded, _all_ series produced
by the rule are discarded, and if it's an alerting rule, _all_ alerts for
the rule, active, pending, or inactive, are cleared as well. The event will be
recorded as an error in the evaluation, and as such no stale markers are
written.
~~~~

Passage 4 (`prom/configuration/unit_testing_rules#2`):

~~~~text
Unit testing for rules > Test file format

```yaml
# This is a list of rule files to consider for testing. Globs are supported.
rule_files:
  [ - <file_name> ]

[ evaluation_interval: <duration> | default = 1m ]

# Setting fuzzy_compare true will very slightly weaken floating point comparisons.
# This will (effectively) ignore differences in the last bit of the mantissa.
[ fuzzy_compare: <boolean> | default = false ]

# The order in which group names are listed below will be the order of evaluation of
# rule groups (at a given evaluation time). The order is guaranteed only for the groups mentioned
below.
# All the groups need not be mentioned below.
group_eval_order:
  [ - <group_name> ]

# All the tests are listed here.
tests:
  [ - <test_group> ]
```
~~~~

**Claims to label:**

- **i029**: If a rule group is still being evaluated when its next evaluation is due, the next evaluation will be skipped.

- **i030**: If a rule group is still being evaluated when its next evaluation is due, the evaluation will continue until it is completed.

- **i031**: The server may also limit the number of requests that can be sent in a single connection to prevent abuse.

- **i032**: Subsequent evaluations of the rule group will continue to be skipped until the initial evaluation either completes or times out.

## Set 9

**Question:** Where does the Prometheus Docker image store its data inside the container?

Passage 1 (`prom/installation#6`):

~~~~text
Installation > Using Docker > Save your Prometheus data

Prometheus data is stored in `/prometheus` dir inside the container, so the data is cleared every
time the container gets restarted. To save your data, you need to set up persistent storage (or bind
mounts) for your container.

Run Prometheus container with persistent storage:

```bash
# Create persistent volume for your data
docker volume create prometheus-data
# Start Prometheus container
docker run \
    -p 9090:9090 \
    -v /path/to/prometheus.yml:/etc/prometheus/prometheus.yml \
    -v prometheus-data:/prometheus \
    prom/prometheus
```
~~~~

Passage 2 (`prom/installation#3`):

~~~~text
Installation > Using Docker

All Prometheus services are available as Docker images on
[Quay.io](https://quay.io/repository/prometheus/prometheus) or
[Docker Hub](https://hub.docker.com/r/prom/prometheus/).

Running Prometheus on Docker is as simple as `docker run -p 9090:9090
prom/prometheus`. This starts Prometheus with a sample
configuration and exposes it on port 9090.

The Prometheus image uses a volume to store the actual metrics. For
production deployments it is highly recommended to use a
[named volume](https://docs.docker.com/storage/volumes/)
to ease managing the data on Prometheus upgrades.
~~~~

Passage 3 (`prom/installation#7`):

~~~~text
Installation > Using Docker > Custom image

To avoid managing a file on the host and bind-mount it, the
configuration can be baked into the image. This works well if the
configuration itself is rather static and the same across all
environments.

For this, create a new directory with a Prometheus configuration and a
`Dockerfile` like this:

```Dockerfile
FROM prom/prometheus
ADD prometheus.yml /etc/prometheus/
```

Now build and run it:

```bash
docker build -t my-prometheus .
docker run -p 9090:9090 my-prometheus
```

A more advanced option is to render the configuration dynamically on start
with some tooling or even have a daemon update it periodically.
~~~~

Passage 4 (`prom/installation#5`):

~~~~text
Installation > Using Docker > Volumes & bind-mount

To provide your own configuration, there are several options. Here are
two examples.

Bind-mount your `prometheus.yml` from the host by running:

```bash
docker run \
    -p 9090:9090 \
    -v /path/to/prometheus.yml:/etc/prometheus/prometheus.yml \
    prom/prometheus
```

Or bind-mount the directory containing `prometheus.yml` onto
`/etc/prometheus` by running:

```bash
docker run \
    -p 9090:9090 \
    -v /path/to/config:/etc/prometheus \
    prom/prometheus
```
~~~~

**Claims to label:**

- **i033**: To avoid managing a file on the host and bind-mount it, the configuration can not be baked into the image.

- **i034**: All Prometheus services are not available as Docker images on Quay.io or Docker Hub.

- **i035**: To save your data, you need to set up persistent storage (or bind mounts) for your container.

- **i036**: Prometheus stores its data inside the container in a specific directory, typically located at /etc/prometheus.

## Set 10

**Question:** With which exit status does the checker end if a rule file has a mistake?

Passage 1 (`prom/configuration/recording_rules#2`):

~~~~text
Defining recording rules > Syntax-checking rules

To quickly check whether a rule file is syntactically correct without starting
a Prometheus server, you can use Prometheus's `promtool` command-line utility
tool:

```bash
promtool check rules /path/to/example.rules.yml
```

The `promtool` binary is part of the `prometheus` archive offered on the
project's [download page](https://prometheus.io/download/).

When the file is syntactically valid, the checker prints a textual
representation of the parsed rules to standard output and then exits with
a `0` return status.

If there are any syntax errors or invalid input arguments, it prints an error
message to standard error and exits with a `1` return status.
~~~~

Passage 2 (`prom/configuration/recording_rules#10`):

~~~~text
Defining recording rules > Failed rule evaluations due to slow evaluation

If a rule group hasn't finished evaluating before its next evaluation is supposed to start (as
defined by the `evaluation_interval`), the next evaluation will be skipped. Subsequent evaluations
of the rule group will continue to be skipped until the initial evaluation either completes or times
out. When this happens, there will be a gap in the metric produced by the recording rule. The
`rule_group_iterations_missed_total` metric will be incremented for each missed iteration of the
rule group.
~~~~

Passage 3 (`prom/configuration/recording_rules#8`):

~~~~text
Defining recording rules > Limiting alerts and series

A limit for alerts produced by alerting rules and series produced recording rules
can be configured per-group. When the limit is exceeded, _all_ series produced
by the rule are discarded, and if it's an alerting rule, _all_ alerts for
the rule, active, pending, or inactive, are cleared as well. The event will be
recorded as an error in the evaluation, and as such no stale markers are
written.
~~~~

Passage 4 (`prom/configuration/unit_testing_rules#8`):

~~~~text
Unit testing for rules > Test file format > `<series>`

#         Observation counts in negative buckets. Each represents an absolute count.
#     - n_offset (int):
#         The starting index of the first entry in the negative buckets.
#     - counter_reset_hint (one of 'unknown', 'reset', 'not_reset' or 'gauge')
#         The counter reset hint associated with this histogram. Defaults to 'unknown' if not set.
#     - custom_values (list of floats in ascending order):
#         The upper limits for custom buckets when schema is -53. 
#         These have the same role as the 'le' numbers in classic histograms.
#         Do not append '+Inf' at the end, it is implicit.
values: <string>
```
~~~~

**Claims to label:**

- **i037**: The checker ends with an exit status of 1 if a rule file has a mistake.

- **i038**: The checker prints a textual representation of the parsed rules to standard output and then exits with a `0` return status.

- **i039**: The limit that wins depends on the specific values and defaults of the storage system.

- **i040**: The event will be recorded as an error in the evaluation, and as such no stale markers are written.
