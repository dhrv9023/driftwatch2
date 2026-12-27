# Items, part 2 of 4: sets 11 to 20

Read [INSTRUCTIONS.md](INSTRUCTIONS.md) first. Write the labels into [labels.csv](labels.csv), not into this file. The claims come from a language model, from the documents, or were changed by a program.

## Set 11

**Question:** How much disk space does Prometheus need per sample on average?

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

Passage 2 (`prom/storage#12`):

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

Passage 3 (`prom/storage#3`):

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

Passage 4 (`prom/storage#1`):

~~~~text
Storage

Prometheus includes a local on-disk time series database, but also optionally integrates with remote
storage systems.
~~~~

**Claims to label:**

- **i041**: Prometheus stores an average of only 1-2 bytes per sample.

- **i042**: Ingested samples are not grouped into two-hour blocks.

- **i043**: The actual disk space required can vary depending on the specific configuration and the amount of data being collected.

- **i044**: Prometheus will retain a minimum of three write-ahead log files.

## Set 12

**Question:** How large are the write-ahead log segments, and how many of them does Prometheus keep at least?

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

Passage 2 (`prom/storage#12`):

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

Passage 3 (`prom/storage#4`):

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

Passage 4 (`prom/storage#9`):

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

**Claims to label:**

- **i045**: High-traffic servers may retain more than three WAL files in order to keep at least two hours of raw data.

- **i046**: The write-ahead log segments are 128MB in size, and Prometheus keeps at least three write-ahead log files.

- **i047**: The write-ahead log segments in Prometheus are typically 100 MB in size, and the number of segments is configurable and can be set to at least 1000.

- **i048**: The remaining 30-20% buffer covers the temporary extra space required by in-progress compactions (see Compaction), which keep both the source blocks and the newly compacted block on disk at the same time before the old blocks are removed.

## Set 13

**Question:** What becomes of my own label on a notification rule if it clashes with a label that is already there?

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

Passage 2 (`prom/configuration/alerting_rules#5`):

~~~~text
Alerting rules > Defining alerting rules > Templating

Label and annotation values can be templated using [console
templates](https://prometheus.io/docs/visualization/consoles).  The `$labels`
variable holds the label key/value pairs of an alert instance. The configured
external labels can be accessed via the `$externalLabels` variable. The
`$value` variable holds the evaluated value of an alert instance.

    # To insert a firing element's label values:
    {{ $labels.<labelname> }}
    # To insert the numeric expression value of the firing element:
    {{ $value }}

Examples:
~~~~

Passage 3 (`prom/configuration/alerting_rules#2`):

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

Passage 4 (`prom/configuration/alerting_rules#7`):

~~~~text
Alerting rules > Inspecting alerts during runtime

To manually inspect which alerts are active (pending or firing), navigate to
the "Alerts" tab of your Prometheus instance. This will show you the exact
label sets for which each defined alert is currently active.

For pending and firing alerts, Prometheus also stores synthetic time series of
the form `ALERTS{alertname="<alert name>", alertstate="<pending or firing>", <additional alert
labels>}`.
The sample value is set to `1` as long as the alert is in the indicated active
(pending or firing) state, and the series is marked stale when this is no
longer the case.
~~~~

**Claims to label:**

- **i049**: Reserved metric schema labels (`__name__`, `__type__`, `__unit__`) are stripped from alerts, while `__type__` and `__unit__` are stripped from the synthetic `ALERTS` and `ALERTS_FOR_STATE` series.

- **i050**: The sample value is set to `2` as long as the alert is in the indicated active (pending or firing) state, and the series is marked stale when this is no longer the case.

- **i051**: The existing labels will be retained, and the new label will be added to the list of labels associated with the notification rule.

- **i052**: Any existing conflicting labels will be overwritten.

## Set 14

**Question:** What does a client get when it sends more web requests than allowed, and does logging in help?

Passage 1 (`prom/configuration/https#6`):

~~~~text
HTTPS and authentication

# required. Passwords are hashed with bcrypt.
basic_auth_users:
  [ <string>: <secret> ... ]

# Rate limiting of requests to the web server, using a token bucket.
# Requests over the limit are rejected with HTTP 429 Too Many Requests.
# A single limit applies to all requests from all clients, and is checked
# before authentication.
# This can not be changed on the fly.
[ rate_limit:
  # Average time between requests: one request is allowed per interval,
  # with bursts up to burst. Set to 0 to disable the rate limiter.
  [ interval: <duration> | default = 0 ]
  # Number of requests permitted in a burst. Must be at least 1 when the
  # rate limiter is enabled, otherwise all requests are rejected.
  [ burst: <int> | default = 0 ] ]
```
~~~~

Passage 2 (`prom/http_sd#5`):

~~~~text
Writing HTTP service discovery > Requirements of HTTP SD endpoints

instance does not send its hostname and it
is not possible for a SD endpoint to know if the SD requests is the first one
after a restart or not.

The URL to the HTTP SD is not considered secret. The authentication and any API
keys should be passed with the appropriate authentication mechanisms. Prometheus
supports TLS authentication, basic authentication, OAuth2, and authorization
headers.
~~~~

Passage 3 (`prom/configuration/alerting_rules#6`):

~~~~text
Alerting rules > Defining alerting rules > Templating

```yaml
groups:
- name: example
  rules:

  # Alert for any instance that is unreachable for >5 minutes.
  - alert: InstanceDown
    expr: up == 0
    for: 5m
    labels:
      severity: page
    annotations:
      summary: "Instance {{ $labels.instance }} down"
      description: "{{ $labels.instance }} of job {{ $labels.job }} has been down for more than 5
      minutes."

  # Alert for any instance that has a median request latency >1s.
  - alert: APIHighRequestLatency
    expr: api_http_request_latencies_second{quantile="0.5"} > 1
    for: 10m
    annotations:
      summary: "High request latency on {{ $labels.instance }}"
      description: "{{ $labels.instance }} has a median request latency above 1s (current value: {{
      $value }}s)"
```
~~~~

Passage 4 (`prom/configuration/alerting_rules#2`):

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

**Claims to label:**

- **i053**: Prometheus, a popular open-source monitoring system, typically requires approximately 100MB of disk space per sample for storing metrics data.

- **i054**: The client gets HTTP 429 Too Many Requests.

- **i055**: When a client sends more web requests than allowed, the server typically returns an error message indicating that the request is too large.

- **i056**: Alerting rules without the `for` clause will become active on the first evaluation.

## Set 15

**Question:** Under which series name can I query which notifications are currently waiting or active?

Passage 1 (`prom/configuration/alerting_rules#7`):

~~~~text
Alerting rules > Inspecting alerts during runtime

To manually inspect which alerts are active (pending or firing), navigate to
the "Alerts" tab of your Prometheus instance. This will show you the exact
label sets for which each defined alert is currently active.

For pending and firing alerts, Prometheus also stores synthetic time series of
the form `ALERTS{alertname="<alert name>", alertstate="<pending or firing>", <additional alert
labels>}`.
The sample value is set to `1` as long as the alert is in the indicated active
(pending or firing) state, and the series is marked stale when this is no
longer the case.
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

Passage 3 (`prom/configuration/alerting_rules#2`):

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

- **i057**: Please provide more context or information so I can assist you better.

- **i058**: The sample value is set to 1 as long as the alert is in the indicated active (pending or firing) state, and the series is marked stale when this is no longer the case.

- **i059**: Alerting rules are not configured in Prometheus in the same way as recording rules.

- **i060**: For pending and firing alerts, Prometheus also stores synthetic time series of the form `ALERTS{alertname="<alert name>", alertstate="<pending or firing>", <additional alert labels>}`.

## Set 16

**Question:** Which scrape option should be enabled when federating, so that labels of the source server are not overwritten?

Passage 1 (`prom/federation#6`):

~~~~text
Federation > Configuring federation

```yaml
scrape_configs:
  - job_name: 'federate'
    scrape_interval: 15s

    honor_labels: true
    metrics_path: '/federate'

    params:
      'match[]':
        - '{job="prometheus"}'
        - '{__name__=~"job:.*"}'

    static_configs:
      - targets:
        - 'source-prometheus-1:9090'
        - 'source-prometheus-2:9090'
        - 'source-prometheus-3:9090'
```
~~~~

Passage 2 (`prom/federation#5`):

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

- **i061**: Each `source-prometheus-{1,2,3}:9090` argument needs to specify an instant vector selector like `up` or `{job="api-server"}`.

- **i062**: The rule group will not be skipped or paused, and the evaluation will proceed to the next rule in the group.

- **i063**: At least one `match[]` URL parameter must be specified to select the series to expose.

- **i064**: The scrape option should be enabled when federating, so that labels of the source server are not overwritten.

## Set 17

**Question:** Which component handles silencing, summarization and rate limiting of alert notifications?

Passage 1 (`prom/configuration/alerting_rules#6`):

~~~~text
Alerting rules > Defining alerting rules > Templating

```yaml
groups:
- name: example
  rules:

  # Alert for any instance that is unreachable for >5 minutes.
  - alert: InstanceDown
    expr: up == 0
    for: 5m
    labels:
      severity: page
    annotations:
      summary: "Instance {{ $labels.instance }} down"
      description: "{{ $labels.instance }} of job {{ $labels.job }} has been down for more than 5
      minutes."

  # Alert for any instance that has a median request latency >1s.
  - alert: APIHighRequestLatency
    expr: api_http_request_latencies_second{quantile="0.5"} > 1
    for: 10m
    annotations:
      summary: "High request latency on {{ $labels.instance }}"
      description: "{{ $labels.instance }} has a median request latency above 1s (current value: {{
      $value }}s)"
```
~~~~

Passage 2 (`prom/configuration/alerting_rules#8`):

~~~~text
Alerting rules > Sending alert notifications

Prometheus's alerting rules are good at figuring what is broken *right now*, but
they are not a fully-fledged notification solution. Another layer is needed to
add summarization, notification rate limiting, silencing and alert dependencies
on top of the simple alert definitions. In Prometheus's ecosystem, the
[Alertmanager](https://prometheus.io/docs/alerting/alertmanager/) takes on this
role. Thus, Prometheus may be configured to periodically send information about
alert states to an Alertmanager instance, which then takes care of dispatching
the right notifications.
Prometheus can be [configured](configuration.md) to automatically discover available
Alertmanager instances through its service discovery integrations.
~~~~

Passage 3 (`prom/configuration/alerting_rules#2`):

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

- **i065**: The component that handles silencing, summarization, and rate limiting of alert notifications is the Alert Manager.

- **i066**: Another layer is needed to add summarization, notification rate limiting, silencing and alert dependencies on top of the simple alert definitions.

- **i067**: Elements that are not active, but not firing yet, are in the pending state.

- **i068**: Prometheus can not be configured to automatically discover available Alertmanager instances through its service discovery integrations.

## Set 18

**Question:** Which features does agent mode disable?

Passage 1 (`prom/prometheus_agent#4`):

~~~~text
Prometheus Agent Mode > Prometheus Agent Mode > Benefits of agent mode

- Improved efficiency. The customized Agent TSDB WAL removes the data immediately after successful
writes. If it cannot reach the remote endpoint, it persists the data temporarily on the disk until
the remote endpoint is back online. This is currently limited to a two-hour buffer only, similar to
non-agent Prometheus. This means that there is no need to build chunks of data in memory or maintain
a full index for querying purposes. Essentially the Agent mode uses a fraction of the resources that
a normal Prometheus server would use in a similar situation.
- Agent mode enables easier [horizontal scalability for
ingestion](https://prometheus.io/blog/2021/11/16/agent/#the-dream-auto-scalable-metric-ingestion).
~~~~

Passage 2 (`prom/prometheus_agent#5`):

~~~~text
Prometheus Agent Mode > Prometheus Agent Mode > Downsides of agent mode

- No local queries. You can not query the local Prometheus instance.
- Recording rules are not possible. You can not pre-summarize data for sending to remote write.
Rules must be done remotely.
- No alerting. All alerting must be done by the remote system.
~~~~

Passage 3 (`prom/prometheus_agent#7`):

~~~~text
Prometheus Agent Mode > Prometheus Agent Mode > How to Use Agent Mode in Detail

flag's help string. "Use with server mode only" means it's only for server mode. If you don't see
any mention like this, it means the flag is shared.

The Agent mode accepts the same scrape configuration with the same discovery options and remote
write options. It also exposes a web UI on port 9095 with disabled query capabilities but shows
build info, configuration, targets, and service discovery information as in a normal Prometheus
server.
~~~~

Passage 4 (`prom/prometheus_agent#1`):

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

**Claims to label:**

- **i069**: Agent mode disables the following features: 1.

- **i070**: By converting the sample to a histogram, the server can provide a more detailed and accurate representation of the distribution of values in the dataset.

- **i071**: Agent mode enables easier horizontal scalability for ingestion.

- **i072**: Rules must not be done remotely.

## Set 19

**Question:** What does Prometheus do if refreshing the target list over HTTP service discovery fails?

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

Passage 2 (`prom/http_sd#1`):

~~~~text
Writing HTTP service discovery

Prometheus provides a generic [HTTP Service
Discovery](https://prometheus.io/docs/prometheus/latest/configuration/configuration/#http_sd_config),
that enables it to discover targets over an HTTP endpoint.

The HTTP Service Discovery is complementary to the supported service
discovery mechanisms, and is an alternative to [File-based Service
Discovery](https://prometheus.io/docs/guides/file-sd/#use-file-based-service-discovery-to-discover-scrape-targets).
~~~~

Passage 3 (`prom/http_sd#5`):

~~~~text
Writing HTTP service discovery > Requirements of HTTP SD endpoints

instance does not send its hostname and it
is not possible for a SD endpoint to know if the SD requests is the first one
after a restart or not.

The URL to the HTTP SD is not considered secret. The authentication and any API
keys should be passed with the appropriate authentication mechanisms. Prometheus
supports TLS authentication, basic authentication, OAuth2, and authorization
headers.
~~~~

Passage 4 (`prom/getting_started#3`):

~~~~text
Getting started > Configuring Prometheus to monitor itself

Prometheus collects metrics from _targets_ by scraping metrics HTTP
endpoints. Since Prometheus exposes data in the same
manner about itself, it can also scrape and monitor its own health.

While a Prometheus server that collects only data about itself is not very
useful, it is a good starting example. Save the following basic
Prometheus configuration as a file named `prometheus.yml`:

```yaml
global:
  scrape_interval:     15s # By default, scrape targets every 15 seconds.

  # Attach these labels to any time series or alerts when communicating with
  # external systems (federation, remote storage, Alertmanager).
  external_labels:
    monitor: 'codelab-monitor'

# A scrape configuration containing exactly one endpoint to scrape:
# Here it's Prometheus itself.
scrape_configs:
  # The job name is added as a label `job=<job_name>` to any timeseries scraped from this config.
  - job_name: 'prometheus'

    # Override the global default and scrape targets from this job every 5 seconds.
    scrape_interval: 5s

    static_configs:
      - targets: ['localhost:9090']
```
~~~~

**Claims to label:**

- **i073**: Prometheus provides a generic HTTP Service Discovery, that enables it to discover targets over an HTTP endpoint.

- **i074**: Prometheus keeps using the current targets list.

- **i075**: If refreshing the target list over HTTP service discovery fails, Prometheus will attempt to refresh the target list using the next available method, which could be a different HTTP endpoint, a DNS lookup, or a static configuration file.

- **i076**: Target lists are not unordered.

## Set 20

**Question:** What happens to integer or float samples when one server pulls them from another, compared with histograms?

Passage 1 (`prom/federation#1`):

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

Passage 2 (`prom/configuration/unit_testing_rules#6`):

~~~~text
Unit testing for rules > Test file format > `<series>`

#     3. ' 1x4' becomes '1 1 1 1 1' - shorthand for '1+0x4', series starts at 1, then 4 further
samples incrementing by 0.
#     4. ' 1 _x3 stale' becomes '1 _ _ _ stale' - the missing sample cannot increment, so 3 missing
samples are produced by the '_x3' expression.
#
# Native histogram notation:
#     Native histograms can be used instead of floating point numbers using the following notation:
#     {{schema:1 sum:-0.3 count:3.1 z_bucket:7.1 z_bucket_w:0.05 buckets:[5.1 10 7] offset:-3
n_buckets:[4.1 5] n_offset:-5 counter_reset_hint:gauge}}
#     Native histograms support the same expanding notation as floating point numbers, i.e. 'axn',
'a+bxn' and 'a-bxn'.
#     All properties are optional and default to 0. The order is not important. The following
properties are supported:
#     - schema (int):
#         Currently valid schema numbers are -53 and -4 <= n <= 8.
#         Schema -53 is the custom buckets schema, upper bucket boundaries are defined in
custom_values
#         like for classic histograms, and you shouldn't use z_bucket, z_bucket_w, n_buckets,
n_offset.
~~~~

Passage 3 (`prom/configuration/unit_testing_rules#8`):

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

Passage 4 (`prom/configuration/template_examples#4`):

~~~~text
Template examples > Display one value

```
{{ with query "some_metric{instance='someinstance'}" }}
  {{ . | first | value | humanize }}
{{ end }}
```

Go and Go's templating language are both strongly typed, so one must check that
samples were returned to avoid an execution error. For example this could
happen if a scrape or rule evaluation has not run yet, or a host was down.

The included `prom_query_drilldown` template handles this, allows for
formatting of results, and linking to the [expression
browser](https://prometheus.io/docs/visualization/browser/).
~~~~

**Claims to label:**

- **i077**: Logging in can help by providing detailed information about the client's behavior, which can be used to identify and prevent abuse.

- **i078**: Integer or float samples are always federated as 'untyped', while histogram samples are federated with their full type information.

- **i079**: When an integer or float sample is pulled from another server, it is typically converted to a histogram.

- **i080**: The included `prom_query_drilldown` template handles this, allows for formatting of results, and linking to the expression browser.
