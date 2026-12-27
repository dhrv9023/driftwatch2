# Items, part 3 of 4: sets 21 to 30

Read [INSTRUCTIONS.md](INSTRUCTIONS.md) first. Write the labels into [labels.csv](labels.csv), not into this file. The claims come from a language model, from the documents, or were changed by a program.

## Set 21

**Question:** Which kinds of data cannot be carried over when old metrics are imported as OpenMetrics files?

Passage 1 (`prom/storage#18`):

~~~~text
Storage > Backfilling from OpenMetrics format > Overview

If a user wants to create blocks into the TSDB from data that is in
[OpenMetrics](https://openmetrics.io/) format, they can do so using backfilling.
However, they should be careful and note that it is not safe to backfill data
from the last 3 hours (the current head block) as this time range may overlap
with the current head block Prometheus is still mutating. Backfilling will
create new TSDB blocks, each containing two hours of metrics data. This limits
the memory requirements of block creation. Compacting the two hour blocks into
larger blocks is later done by the Prometheus server itself.

A typical use case is to migrate metrics data from a different monitoring system
or time-series database to Prometheus. To do so, the user must first convert the
source data into [OpenMetrics](https://openmetrics.io/) format, which is the
input format for the backfilling as described below.

Note that native histograms and staleness markers are not supported by this
procedure, as they cannot be represented in the OpenMetrics format.
~~~~

Passage 2 (`prom/storage#21`):

~~~~text
Storage > Backfilling from OpenMetrics format > Usage > Longer Block Durations

--allow-incompatible-block-duration` creates the daily blocks
that other TSDB systems, such as Cortex, Mimir and Thanos, expect.

While larger blocks may improve the performance of backfilling large datasets,
drawbacks exist as well. Time-based retention policies must keep the entire block
around if even one sample of the (potentially large) block is still within the
retention policy. Conversely, size-based retention policies will remove the entire
block even if the TSDB only goes over the size limit in a minor way.

Therefore, backfilling with few blocks, thereby choosing a larger block duration,
must be done with care and is not recommended for any production instances.
~~~~

Passage 3 (`prom/storage#19`):

~~~~text
Storage > Backfilling from OpenMetrics format > Usage

Backfilling can be used via the `promtool` command line. `promtool` will write the blocks
to a directory. By default this output directory is ./data/, you can change it by
using the name of the desired output directory as an optional argument in the sub-command.

```
promtool tsdb create-blocks-from openmetrics <input file> [<output directory>]
```

After the creation of the blocks, move it to the data directory of Prometheus.
If there is an overlap with the existing blocks in Prometheus, the flag
`--storage.tsdb.allow-overlapping-blocks` needs to be set for Prometheus versions
v2.38 and below. Note that any backfilled data is subject to the retention
configured for your Prometheus server (by time or size).
~~~~

Passage 4 (`prom/federation#1`):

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

**Claims to label:**

- **i081**: Backfilling can be used via the `promtool` command line.

- **i082**: Note that any backfilled data is not subject to the retention configured for your Prometheus server (by time or size).

- **i083**: Old metrics that were previously exported as OpenMetrics files cannot be carried over when they are imported as new OpenMetrics files.

- **i084**: Native histograms and staleness markers are not supported by this procedure, as they cannot be represented in the OpenMetrics format.

## Set 22

**Question:** What happens to the results of a rule that produces more series than its group allows?

Passage 1 (`prom/configuration/recording_rules#8`):

~~~~text
Defining recording rules > Limiting alerts and series

A limit for alerts produced by alerting rules and series produced recording rules
can be configured per-group. When the limit is exceeded, _all_ series produced
by the rule are discarded, and if it's an alerting rule, _all_ alerts for
the rule, active, pending, or inactive, are cleared as well. The event will be
recorded as an error in the evaluation, and as such no stale markers are
written.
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

Passage 3 (`prom/configuration/unit_testing_rules#5`):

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

Passage 4 (`prom/configuration/recording_rules#3`):

~~~~text
Defining recording rules > Recording rules

Recording rules allow you to precompute frequently needed or computationally
expensive expressions and save their result as a new set of time series.
Querying the precomputed result will then often be much faster than executing
the original expression every time it is needed. This is especially useful for
dashboards, which need to query the same expression repeatedly every time they
refresh.

Recording and alerting rules exist in a rule group. Rules within a group are
run sequentially at a regular interval, with the same evaluation time.
The names of recording rules must be
[valid metric names](https://prometheus.io/docs/concepts/data_model/#metric-names-and-labels).
The names of alerting rules must be
[valid label values](https://prometheus.io/docs/concepts/data_model/#metric-names-and-labels).

The syntax of a rule file is:

```yaml
groups:
  [ - <rule_group> ]
```

A simple example rules file would be:

```yaml
groups:
  - name: example
    rules:
    - record: code:prometheus_http_requests_total:sum
      expr: sum by (code) (prometheus_http_requests_total)
```
~~~~

**Claims to label:**

- **i085**: If a notification rule's label clashes with an existing label, the new label will be added to the existing labels.

- **i086**: When the limit is exceeded, all series produced by the rule are discarded, and if it's an alerting rule, all alerts for the rule, active, pending, or inactive, are cleared as well.

- **i087**: In Prometheus, if a rule produces more series than its group allows, the results are discarded.

- **i088**: Recording and alerting rules exist in a rule group.

## Set 23

**Question:** Which signal makes a running Prometheus reload its configuration?

Passage 1 (`prom/getting_started#16`):

~~~~text
Getting started > Reloading configuration

As mentioned in the [configuration documentation](configuration/configuration.md) a
Prometheus instance can have its configuration reloaded without restarting the
process by using the `SIGHUP` signal. If you're running on Linux this can be
performed by using `kill -s SIGHUP <PID>`, replacing `<PID>` with your Prometheus
process ID.
~~~~

Passage 2 (`prom/getting_started#17`):

~~~~text
Getting started > Shutting down your instance gracefully

While Prometheus does have recovery mechanisms in the case that there is an
abrupt process failure it is recommended to use signals or interrupts for a
clean shutdown of a Prometheus instance. On Linux, this can be done by sending
the `SIGTERM` or `SIGINT` signals to the Prometheus process. For example, you
can use `kill -s <SIGNAL> <PID>`, replacing `<SIGNAL>` with the signal name
and `<PID>` with the Prometheus process ID. Alternatively, you can press the
interrupt character at the controlling terminal, which by default is `^C` (Control-C).
~~~~

Passage 3 (`prom/getting_started#5`):

~~~~text
Getting started > Starting Prometheus

To start Prometheus with your newly created configuration file, change to the
directory containing the Prometheus binary and run:

```bash
# Start Prometheus.
# By default, Prometheus stores its database in ./data (flag --storage.tsdb.path).
./prometheus --config.file=prometheus.yml
```

Prometheus should start up. You should also be able to browse to a status page
about itself at [localhost:9090](http://localhost:9090). Give it a couple of
seconds to collect data about itself from its own HTTP metrics endpoint.

You can also verify that Prometheus is serving metrics about itself by
navigating to its metrics endpoint:
[localhost:9090/metrics](http://localhost:9090/metrics)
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

- **i089**: You should also be able to browse to a status page about itself at localhost:18180.

- **i090**: The signal that makes a running Prometheus reload its configuration is the SIGUSR1 signal.

- **i091**: While Prometheus does have recovery mechanisms in the case that there is an abrupt process failure it is recommended to use signals or interrupts for a clean shutdown of a Prometheus instance.

- **i092**: The Prometheus Agent is not an operational mode built into the Prometheus binary with the same scraping APIs, semantics, configuration, and discovery mechanism; this agent mode disables some of Prometheus' usual features(TSDB, alerting, and rule evaluations) and optimizes the binary for scraping and remote writing to remote locations.

## Set 24

**Question:** Does a discovery endpoint learn which server is asking, or whether that server was just restarted?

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

Passage 3 (`prom/http_sd#1`):

~~~~text
Writing HTTP service discovery

Prometheus provides a generic [HTTP Service
Discovery](https://prometheus.io/docs/prometheus/latest/configuration/configuration/#http_sd_config),
that enables it to discover targets over an HTTP endpoint.

The HTTP Service Discovery is complementary to the supported service
discovery mechanisms, and is an alternative to [File-based Service
Discovery](https://prometheus.io/docs/guides/file-sd/#use-file-based-service-discovery-to-discover-scrape-targets).
~~~~

Passage 4 (`prom/http_sd#3`):

~~~~text
Writing HTTP service discovery > Requirements of HTTP SD endpoints

If you implement an HTTP SD endpoint, here are a few requirements you should be
aware of.

The response is consumed as is, unmodified. On each refresh interval (default: 1
minute), Prometheus will perform a GET request to the HTTP SD endpoint. The GET
request contains a `X-Prometheus-Refresh-Interval-Seconds` HTTP header with the
refresh interval.

The SD endpoint must answer with an HTTP 200 response, with the HTTP Header
`Content-Type: application/json`. The answer must be UTF-8 formatted.
If no targets should be transmitted, HTTP 200 must also be emitted, with
an empty list `[]`. Target lists are unordered.
~~~~

**Claims to label:**

- **i093**: The GET request contains a `X-Prometheus-Refresh-Interval-Seconds` HTTP header with the refresh interval.

- **i094**: Prometheus caches target lists.

- **i095**: The `[]` counter metric tracks the number of refresh failures and the `prometheus_sd_refresh_duration_seconds` summary can be used to track HTTP SD refresh attempts or performance.

- **i096**: There is not no support for incremental updates.

## Set 25

**Question:** Which clause keeps an alert firing after its condition is no longer met?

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

Passage 3 (`prom/configuration/alerting_rules#7`):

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

- **i097**: The `ALERTS_FOR_STATE` clause allows specifying a set of additional labels to be attached to the alert.

- **i098**: The `keep_firing_for` clause keeps an alert firing for the specified duration after the firing condition was last met.

- **i099**: The optional `for` clause causes Prometheus to wait for a certain duration between first encountering a new expression output vector element and counting an alert as firing for this element.

- **i100**: The clause that keeps an alert firing after its condition is no longer met is the `onupdate` clause.

## Set 26

**Question:** Which endpoint does a Prometheus server expose for federation, and which URL parameter is required?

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

Passage 2 (`prom/federation#4`):

~~~~text
Federation > Use cases > Cross-service federation

In cross-service federation, a Prometheus server of one service is configured
to scrape selected data from another service's Prometheus server to enable
alerting and queries against both datasets within a single server.

For example, a cluster scheduler running multiple services might expose
resource usage information (like memory and CPU usage) about service instances
running on the cluster. On the other hand, a service running on that cluster
will only expose application-specific service metrics. Often, these two sets of
metrics are scraped by separate Prometheus servers. Using federation, the
Prometheus server containing service-level metrics may pull in the cluster
resource usage metrics about its specific service from the cluster Prometheus,
so that both sets of metrics can be used within that server.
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

Passage 4 (`prom/federation#6`):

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

**Claims to label:**

- **i101**: To ensure that the container starts with the expected options, you should specify the start options in the container's configuration file or pass them as environment variables.

- **i102**: On the other hand, a service running on that cluster will only expose application-specific service metrics.

- **i103**: If multiple `source-prometheus-{1,2,3}:9090` parameters are provided, the union of all matched series is selected.

- **i104**: The `/federate` endpoint is exposed for federation, and the `match[]` URL parameter is required.

## Set 27

**Question:** How far back can data from another monitoring system safely be imported, and how close to the present must it stop?

Passage 1 (`prom/storage#18`):

~~~~text
Storage > Backfilling from OpenMetrics format > Overview

If a user wants to create blocks into the TSDB from data that is in
[OpenMetrics](https://openmetrics.io/) format, they can do so using backfilling.
However, they should be careful and note that it is not safe to backfill data
from the last 3 hours (the current head block) as this time range may overlap
with the current head block Prometheus is still mutating. Backfilling will
create new TSDB blocks, each containing two hours of metrics data. This limits
the memory requirements of block creation. Compacting the two hour blocks into
larger blocks is later done by the Prometheus server itself.

A typical use case is to migrate metrics data from a different monitoring system
or time-series database to Prometheus. To do so, the user must first convert the
source data into [OpenMetrics](https://openmetrics.io/) format, which is the
input format for the backfilling as described below.

Note that native histograms and staleness markers are not supported by this
procedure, as they cannot be represented in the OpenMetrics format.
~~~~

Passage 2 (`prom/getting_started#3`):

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

Passage 3 (`prom/getting_started#11`):

~~~~text
Getting started > Configure Prometheus to monitor the sample targets

Go to the expression browser and verify that Prometheus now has information
about time series that these example endpoints expose, such as `node_cpu_seconds_total`.

To check that Prometheus is scraping the new targets, go to
[localhost:9090/targets](http://localhost:9090/targets), or open the **Status**
menu and select **Target health**. Under the `node` job you should see the three
endpoints, each with a state of `UP`. Following the configuration above,
`localhost:8080` and `localhost:8081` are labeled `group="production"` and
`localhost:8082` is labeled `group="canary"`. If an endpoint shows `DOWN`, make
sure the corresponding Node Exporter is still running on that port.

To confirm the metrics are available, first open a target's `/metrics` endpoint
directly, for example [localhost:8080/metrics](http://localhost:8080/metrics), to
see the raw metric names it exposes. Then enter one of them, such as 
`node_cpu_seconds_total`, into the expression browser and click "Execute". This
should return one time series per CPU and mode for each instance, for example:
~~~~

Passage 4 (`prom/storage#21`):

~~~~text
Storage > Backfilling from OpenMetrics format > Usage > Longer Block Durations

--allow-incompatible-block-duration` creates the daily blocks
that other TSDB systems, such as Cortex, Mimir and Thanos, expect.

While larger blocks may improve the performance of backfilling large datasets,
drawbacks exist as well. Time-based retention policies must keep the entire block
around if even one sample of the (potentially large) block is still within the
retention policy. Conversely, size-based retention policies will remove the entire
block even if the TSDB only goes over the size limit in a minor way.

Therefore, backfilling with few blocks, thereby choosing a larger block duration,
must be done with care and is not recommended for any production instances.
~~~~

**Claims to label:**

- **i105**: The maximum safe import range for data from another monitoring system is typically 30 days, and the data must stop at least 30 days before the current time.

- **i106**: Following the configuration above, `localhost:8080` and `localhost:8081` are labeled `group="production"` and `localhost:8082` is labeled `group="canary"`.

- **i107**: The data from another monitoring system can be imported up to 3 hours ago, but it must stop 3 hours before the current head block.

- **i108**: Compacting the two hour blocks into larger blocks is not later done by the Prometheus server itself.

## Set 28

**Question:** Do I have to restart the server after replacing its certificate?

Passage 1 (`prom/getting_started#16`):

~~~~text
Getting started > Reloading configuration

As mentioned in the [configuration documentation](configuration/configuration.md) a
Prometheus instance can have its configuration reloaded without restarting the
process by using the `SIGHUP` signal. If you're running on Linux this can be
performed by using `kill -s SIGHUP <PID>`, replacing `<PID>` with your Prometheus
process ID.
~~~~

Passage 2 (`prom/http_sd#4`):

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

Passage 3 (`prom/configuration/https#3`):

~~~~text
HTTPS and authentication

  # RequireAndVerifyClientCert. Other values are insecure.
  [ client_auth_type: <string> | default = "NoClientCert" ]

  # CA certificate for client certificate authentication to the server.
  [ client_ca_file: <filename> ]

  # Verify that the client certificate has a Subject Alternate Name (SAN)
  # which is an exact match to an entry in this list, else terminate the
  # connection. SAN match can be one or multiple of the following: DNS,
  # IP, e-mail, or URI address from https://pkg.go.dev/crypto/x509#Certificate.
  [ client_allowed_sans:
    [ - <string> ] ]

  # Minimum TLS version that is acceptable.
  [ min_version: <string> | default = "TLS12" ]

  # Maximum TLS version that is acceptable.
  [ max_version: <string> | default = "TLS13" ]

  # List of supported cipher suites for TLS versions up to TLS 1.2. If empty,
  # Go default cipher suites are used. Available cipher suites are documented
  # in the go documentation:
  # https://golang.org/pkg/crypto/tls/#pkg-constants
  #
  # Note that only the cipher returned by the following function are supported:
  # https://pkg.go.dev/crypto/tls#CipherSuites
  [ cipher_suites:
    [ - <string> ] ]

~~~~

Passage 4 (`prom/configuration/https#2`):

~~~~text
HTTPS and authentication

```yaml
tls_server_config:
  # Certificate for server to use to authenticate to client.
  # Expected to be passed as a PEM encoded sequence of bytes as a string.
  #
  # NOTE: If passing the cert inline, cert_file should not be specified below.
  [ cert: <string> ]

  # Key for server to use to authenticate to client.
  # Expected to be passed as a PEM encoded sequence of bytes as a string.
  #
  # NOTE: If passing the key inline, key_file should not be specified below.
  [ key: <secret> ]

  # CA certificate for client certificate authentication to the server.
  # Expected to be passed as a PEM encoded sequence of bytes as a string.
  #
  # NOTE: If passing the client_ca inline, client_ca_file should not be specified below.
  [ client_ca: <string> ]

  # Certificate and key files for server to use to authenticate to client.
  cert_file: <filename>
  key_file: <filename>

  # Server policy for client authentication. Maps to ClientAuth Policies.
  # For more detail on clientAuth options:
  # https://golang.org/pkg/crypto/tls/#ClientAuthType
  #
  # NOTE: If you want to enable client authentication, you need to use
~~~~

**Claims to label:**

- **i109**: Yes, you must restart the server after replacing its certificate because the server's configuration is tied to the certificate.

- **i110**: If an error occurs while fetching an updated targets list, Prometheus keeps using the current targets list.

- **i111**: No, Prometheus does not require a server restart after replacing its certificate.

- **i112**: As mentioned in the configuration documentation a Prometheus instance can have its configuration reloaded without restarting the process by using the `prometheus_sd_refresh_duration_seconds` signal.

## Set 29

**Question:** My disk briefly uses more than the size limit that I configured. Is that a fault?

Passage 1 (`prom/storage#12`):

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

Passage 2 (`prom/storage#6`):

~~~~text
Storage > Local storage > Compaction

The initial two-hour blocks are eventually compacted into longer blocks in the background.

Compaction will create larger blocks containing data spanning up to 10% of the retention time,
or 31 days, whichever is smaller. Because both the source blocks and the new compacted block
must coexist on disk, on-disk size can briefly exceed `storage.tsdb.retention.size`; the
excess is released when the next retention cleanup removes the source blocks.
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

Passage 4 (`prom/storage#10`):

~~~~text
Storage > Local storage > Operational aspects

you
can increase the scrape interval. However, reducing the number of series is
likely more effective, due to compression of samples within a series.

If your local storage becomes corrupted to the point where Prometheus will not
start it is recommended to backup the storage directory and restore the
corrupted block directories from your backups. If you do not have backups the
last resort is to remove the corrupted files. For example you can try removing
individual block directories or the write-ahead-log (WAL) files. Note that this
means losing the data for the time range those blocks or WAL covers.

CAUTION: Non-POSIX compliant filesystems are not supported for Prometheus'
local storage as unrecoverable corruptions may happen. NFS filesystems
(including AWS's EFS) are not supported. NFS could be POSIX-compliant,
but most implementations are not. It is strongly recommended to use a
local filesystem for reliability.

If both time and size retention policies are specified, whichever triggers first
will be used.
~~~~

**Claims to label:**

- **i113**: No, it is not a fault.

- **i114**: NFS could be POSIX-compliant, but most implementations are not.

- **i115**: Yes, if the disk usage exceeds the configured limit, it could indicate an issue with the storage system or the application that is using the disk.

- **i116**: The excess space is released when the next retention cleanup removes the source blocks.

## Set 30

**Question:** Can Prometheus use an NFS file system for its local storage?

Passage 1 (`prom/storage#10`):

~~~~text
Storage > Local storage > Operational aspects

you
can increase the scrape interval. However, reducing the number of series is
likely more effective, due to compression of samples within a series.

If your local storage becomes corrupted to the point where Prometheus will not
start it is recommended to backup the storage directory and restore the
corrupted block directories from your backups. If you do not have backups the
last resort is to remove the corrupted files. For example you can try removing
individual block directories or the write-ahead-log (WAL) files. Note that this
means losing the data for the time range those blocks or WAL covers.

CAUTION: Non-POSIX compliant filesystems are not supported for Prometheus'
local storage as unrecoverable corruptions may happen. NFS filesystems
(including AWS's EFS) are not supported. NFS could be POSIX-compliant,
but most implementations are not. It is strongly recommended to use a
local filesystem for reliability.

If both time and size retention policies are specified, whichever triggers first
will be used.
~~~~

Passage 2 (`prom/storage#1`):

~~~~text
Storage

Prometheus includes a local on-disk time series database, but also optionally integrates with remote
storage systems.
~~~~

Passage 3 (`prom/storage#13`):

~~~~text
Storage > Remote storage integrations

Prometheus's local storage is limited to a single node's scalability and durability.
Instead of trying to solve clustered storage in Prometheus itself, Prometheus offers
a set of interfaces that allow integrating with remote storage systems.
~~~~

Passage 4 (`prom/storage#7`):

~~~~text
Storage > Local storage > Operational aspects

Prometheus has several flags that configure local storage. The most important are:
~~~~

**Claims to label:**

- **i117**: If both time and size retention policies are not specified, whichever triggers first will be used.

- **i118**: NFS filesystems (including AWS's EFS) are not supported.

- **i119**: Yes, Prometheus can use an NFS (Network File System) file system for its local storage.

- **i120**: If you do not have backups the last resort is to remove the corrupted files.
