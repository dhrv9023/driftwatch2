# Items, part 4 of 4: sets 31 to 40

Read [INSTRUCTIONS.md](INSTRUCTIONS.md) first. Write the labels into [labels.csv](labels.csv), not into this file. The claims come from a language model, from the documents, or were changed by a program.

## Set 31

**Question:** What must a discovery endpoint answer when there is nothing to scrape?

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

Passage 2 (`prom/http_sd#3`):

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

- **i121**: The whole list of targets must not be returned on every scrape.

- **i122**: The targets list is not saved across restart.

- **i123**: HTTP 200 must also be emitted, with an empty list [].

- **i124**: The endpoint may also include a status code indicating that the request was successful but there was no data to return.

## Set 32

**Question:** How are passwords stored in the web configuration file for basic authentication?

Passage 1 (`prom/configuration/https#1`):

~~~~text
HTTPS and authentication

Prometheus supports basic authentication and TLS.
This is **experimental** and might change in the future.

To specify which web configuration file to load, use the `--web.config.file` flag.

The file is written in [YAML format](https://en.wikipedia.org/wiki/YAML),
defined by the scheme described below.
Brackets indicate that a parameter is optional. For non-list parameters the
value is set to the specified default.

The file is read upon every http request, such as any change in the
configuration and the certificates is picked up immediately.

Generic placeholders are defined as follows:

* `<boolean>`: a boolean that can take the values `true` or `false`
* `<filename>`: a valid path in the current working directory
* `<secret>`: a regular string that is a secret, such as a password
* `<string>`: a regular string
* `<int>`: a regular integer
* `<duration>`: a duration as accepted by Go's
[time.ParseDuration](https://pkg.go.dev/time#ParseDuration), such as `1s`, `500ms` or `1m30s`;
unlike durations in the main configuration file, the units `d`, `w` and `y` are not supported

A valid example file can be found [here](/documentation/examples/web-config.yml).
~~~~

Passage 2 (`prom/configuration/promtool#3`):

~~~~text
HTTP configuration for promtool

```yaml
# Note that `basic_auth` and `authorization` options are mutually exclusive.

# Sets the `Authorization` header with the configured username and password.
# `username_ref` and `password_ref`refer to the name of the secret within the secret manager.
# `password`, `password_file` and `password_ref` are mutually exclusive.
basic_auth:
  [ username: <string> ]
  [ username_file: <filename> ]
  [ username_ref: <string> ]
  [ password: <secret> ]
  [ password_file: <string> ]
  [ password_ref: <string> ]

# Optional the `Authorization` header configuration.
authorization:
  # Sets the authentication type.
  [ type: <string> | default: Bearer ]
  # Sets the credentials. It is mutually exclusive with
  # `credentials_file`.
  [ credentials: <secret> ]
  # Sets the credentials with the credentials read from the configured file.
  # It is mutually exclusive with `credentials`.
  [ credentials_file: <filename> ]
  [ credentials_ref: <string> ]

# Optional OAuth 2.0 configuration.
# Cannot be used at the same time as basic_auth or authorization.
oauth2:
  [ <oauth2> ]

tls_config:
  [ <tls_config> ]

[ follow_redirects: <bool> | default: true ]

~~~~

Passage 3 (`prom/configuration/promtool#2`):

~~~~text
HTTP configuration for promtool

http request, such as any change in the
configuration and the certificates is picked up immediately.

Generic placeholders are defined as follows:

* `<bool>`: a boolean that can take the values `true` or `false`
* `<filename>`: a valid path to a file
* `<secret>`: a regular string that is a secret, such as a password
* `<string>`: a regular string

A valid example file can be found [here](/documentation/examples/promtool-http-config-file.yml).
~~~~

Passage 4 (`prom/configuration/https#5`):

~~~~text
HTTPS and authentication

    # Unset if blank. Accepted values are deny and sameorigin.
    # https://developer.mozilla.org/en-US/docs/Web/HTTP/Headers/X-Frame-Options
    [ X-Frame-Options: <string> ]
    # Set the X-Content-Type-Options header to HTTP responses.
    # Unset if blank. Accepted value is nosniff.
    # https://developer.mozilla.org/en-US/docs/Web/HTTP/Headers/X-Content-Type-Options
    [ X-Content-Type-Options: <string> ]
    # Set the X-XSS-Protection header to all responses.
    # Unset if blank.
    # https://developer.mozilla.org/en-US/docs/Web/HTTP/Headers/X-XSS-Protection
    [ X-XSS-Protection: <string> ]
    # Set the Strict-Transport-Security header to HTTP responses.
    # Unset if blank.
    # Please make sure that you use this with care as this header might force
    # browsers to load Prometheus and the other applications hosted on the same
    # domain and subdomains over HTTPS.
    # https://developer.mozilla.org/en-US/docs/Web/HTTP/Headers/Strict-Transport-Security
    [ Strict-Transport-Security: <string> ] ]

# Usernames and hashed passwords that have full access to the web
# server via basic authentication. If empty, no basic authentication is
~~~~

**Claims to label:**

- **i125**: You can check a rule file for syntax errors without starting Prometheus by using a text editor or an online syntax checker.

- **i126**: The file is not read upon every http request, such as any change in the configuration and the certificates is picked up immediately.

- **i127**: The file is written in YAML format, defined by the scheme described below.

- **i128**: The exact flags, values, and defaults for this configuration may vary depending on the specific web server software being used, but the general principle remains the same: to store passwords securely by converting them into a format that is not easily reversible.

## Set 33

**Question:** In which directory does an instance without local queries keep its files by default?

Passage 1 (`prom/storage#4`):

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

Passage 2 (`prom/storage#10`):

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

Passage 3 (`prom/storage#5`):

~~~~text
Storage > Local storage > On-disk layout

outages and should be managed like any other single node
database. With proper architecture, it is possible to retain years of
data in local storage.

[Snapshots](querying/api.md#snapshot) are recommended for backups. Backups
made without snapshots run the risk of losing data that was recorded since
the last TSDB block was created, which typically happens every two hours,
covering the last three hours of samples. Excluding the WAL files (the
`chunks_head/`, `wal/`, and `wbl/` directories in `storage.tsdb.path`)
on backup or restore will ensure a coherent backup, in any case, at the
cost of losing the time range covered by the WAL files.

Alternatively, external storage may be used via the
[remote read/write
APIs](https://prometheus.io/docs/operating/integrations/#remote-endpoints-and-storage).
Careful evaluation is required for these systems as they vary greatly in durability,
performance, and efficiency.

For further details on file format, see [TSDB format](/tsdb/docs/format/README.md).
~~~~

Passage 4 (`prom/storage#3`):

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

**Claims to label:**

- **i129**: When series are deleted via the API, the deletion records are stored in separate tombstone files rather than being immediately removed from the chunk segments.

- **i130**: The instance without local queries by default keeps its files in the /tmp directory.

- **i131**: The instance without local queries keeps its files in the `./data` directory by default.

- **i132**: With proper architecture, it is not possible to retain years of data in local storage.

## Set 34

**Question:** Which command runs unit tests for rules?

Passage 1 (`prom/configuration/unit_testing_rules#1`):

~~~~text
Unit testing for rules

You can use `promtool` to test your rules.

```shell
# For a single test file.
./promtool test rules test.yml

# If you have multiple test files, say test1.yml,test2.yml,test3.yml
./promtool test rules test1.yml test2.yml test3.yml
```
~~~~

Passage 2 (`prom/configuration/unit_testing_rules#13`):

~~~~text
Unit testing for rules > Example

This is an example input file for unit testing which passes the test. `test.yml` is the test file
which follows the syntax above and `alerts.yml` contains the alerting rules.

With `alerts.yml` in the same directory, run `./promtool test rules test.yml`.
~~~~

Passage 3 (`prom/configuration/unit_testing_rules#14`):

~~~~text
Unit testing for rules > Example > `test.yml`

```yaml
# This is the main input for unit testing.
# Only this file is passed as command line argument.

rule_files:
    - alerts.yml

evaluation_interval: 1m

tests:
    # Test 1.
    - interval: 1m
      # Series data.
      input_series:
          - series: 'up{job="prometheus", instance="localhost:9090"}'
            values: '0 0 0 0 0 0 0 0 0 0 0 0 0 0 0'
          - series: 'up{job="node_exporter", instance="localhost:9100"}'
            values: '1+0x6 0 0 0 0 0 0 0 0' # 1 1 1 1 1 1 1 0 0 0 0 0 0 0 0
          - series: 'go_goroutines{job="prometheus", instance="localhost:9090"}'
            values: '10+10x2 30+20x5' # 10 20 30 30 50 70 90 110 130
          - series: 'go_goroutines{job="node_exporter", instance="localhost:9100"}'
            values: '10+10x7 10+30x4' # 10 20 30 40 50 60 70 80 10 40 70 100 130

      # Unit test for alerting rules.
      alert_rule_test:
          # Unit test 1.
          - eval_time: 10m
            alertname: InstanceDown
            exp_alerts:
                # Alert 1.
                - exp_labels:
                      severity: page
                      instance: localhost:9090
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

- **i133**: The certificate is used to authenticate the server's identity, and changing it requires a full reconfiguration of the server's settings.

- **i134**: When you add a custom start option to a container, it can override the default start options.

- **i135**: Alternatively, you can use online tools like the one provided by the Prometheus project itself, which allows you to upload a rule file and check for syntax errors directly in your web browser.

- **i136**: You can use `promtool` to test your rules.

## Set 35

**Question:** How can I check a rule file for syntax errors without starting Prometheus?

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

Passage 2 (`prom/configuration/recording_rules#1`):

~~~~text
Defining recording rules > Configuring rules

Prometheus supports two types of rules which may be configured and then
evaluated at regular intervals: recording rules and [alerting
rules](alerting_rules.md). To include rules in Prometheus, create a file
containing the necessary rule statements and have Prometheus load the file via
the `rule_files` field in the [Prometheus configuration](configuration.md).
Rule files use YAML.

The rule files can be reloaded at runtime by sending `SIGHUP` to the Prometheus
process. The changes are only applied if all rule files are well-formatted.
~~~~

Passage 3 (`prom/getting_started#14`):

~~~~text
Getting started > Configure rules for aggregating scraped data into new time series

To make Prometheus pick up this new rule, add a `rule_files` statement in your `prometheus.yml`. The
config should now
look like this:

```yaml
global:
  scrape_interval:     15s # By default, scrape targets every 15 seconds.
  evaluation_interval: 15s # Evaluate rules every 15 seconds.

  # Attach these extra labels to all timeseries collected by this Prometheus instance.
  external_labels:
    monitor: 'codelab-monitor'

rule_files:
  - 'prometheus.rules.yml'

scrape_configs:
  - job_name: 'prometheus'

    # Override the global default and scrape targets from this job every 5 seconds.
    scrape_interval: 5s

    static_configs:
      - targets: ['localhost:9090']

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

Passage 4 (`prom/getting_started#5`):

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

**Claims to label:**

- **i137**: To make Prometheus pick up this new rule, add a `1` statement in your `prometheus.yml`.

- **i138**: Rule files use YAML.

- **i139**: If there are any syntax errors or invalid input arguments, it prints an error message to standard error and exits with a `2` return status.

- **i140**: Some popular text editors include Visual Studio Code, Sublime Text, and Atom.

## Set 36

**Question:** Why does my container ignore its usual start options after I add one of my own?

Passage 1 (`prom/installation#4`):

~~~~text
Installation > Using Docker > Setting command line parameters

The Docker image is started with a number of default command line parameters, which
can be found in the [Dockerfile](https://github.com/prometheus/prometheus/blob/main/Dockerfile)
(adjust the link to correspond with the version in use).

If you want to add extra command line parameters to the `docker run` command,
you will need to re-add these yourself as they will be overwritten.
~~~~

Passage 2 (`prom/getting_started#16`):

~~~~text
Getting started > Reloading configuration

As mentioned in the [configuration documentation](configuration/configuration.md) a
Prometheus instance can have its configuration reloaded without restarting the
process by using the `SIGHUP` signal. If you're running on Linux this can be
performed by using `kill -s SIGHUP <PID>`, replacing `<PID>` with your Prometheus
process ID.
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

- **i141**: If you want to add extra command line parameters to the `docker run` command, you will need to re-add these yourself as they will be overwritten.

- **i142**: Restarting the server ensures that all processes are properly updated and that the new certificate is recognized by the server.

- **i143**: Prometheus should start up.

- **i144**: Additionally, if the custom start option is not specified in the container's configuration file, it will be ignored.

## Set 37

**Question:** Where is the arithmetic of a remote read query done: at the remote system or locally?

Passage 1 (`prom/storage#16`):

~~~~text
Storage > Remote storage integrations > Overview

and
[remote read](configuration/configuration.md#remote_read) sections of the Prometheus
configuration documentation.

Note that on the read path, Prometheus only fetches raw series data for a set of
label selectors and time ranges from the remote end. All PromQL evaluation on the
raw data still happens in Prometheus itself. This means that remote read queries
have some scalability limit, since all necessary data needs to be loaded into the
querying Prometheus server first and then processed there. However, supporting
fully distributed evaluation of PromQL was deemed infeasible for the time being.

Prometheus also serves both protocols. The built-in remote write receiver can be enabled
by setting the `--web.enable-remote-write-receiver` command line flag. When enabled,
the remote write receiver endpoint is `/api/v1/write`. The remote read endpoint is
available on
[`/api/v1/read`](https://prometheus.io/docs/prometheus/latest/querying/remote_read_api/).
~~~~

Passage 2 (`prom/storage#13`):

~~~~text
Storage > Remote storage integrations

Prometheus's local storage is limited to a single node's scalability and durability.
Instead of trying to solve clustered storage in Prometheus itself, Prometheus offers
a set of interfaces that allow integrating with remote storage systems.
~~~~

Passage 3 (`prom/storage#15`):

~~~~text
Storage > Remote storage integrations > Overview

read and write protocols both use a snappy-compressed protocol buffer encoding over
HTTP. The read protocol is not yet considered as stable API.

The write protocol has a [stable specification for 1.0
version](https://prometheus.io/docs/specs/remote_write_spec/)
and [experimental specification for 2.0
version](https://prometheus.io/docs/specs/remote_write_spec_2_0/),
both supported by Prometheus server.

For details on configuring remote storage integrations in Prometheus as a client, see the
[remote write](configuration/configuration.md#remote_write) and
[remote read](configuration/configuration.md#remote_read) sections of the Prometheus
configuration documentation.
~~~~

Passage 4 (`prom/storage#14`):

~~~~text
Storage > Remote storage integrations > Overview

Prometheus integrates with remote storage systems in four ways:

- Prometheus can write samples that it ingests to a remote URL in a [Remote Write
format](https://prometheus.io/docs/specs/remote_write_spec_2_0/).
- Prometheus can receive samples from other clients in a [Remote Write
format](https://prometheus.io/docs/specs/remote_write_spec_2_0/).
- Prometheus can read (back) sample data from a remote URL in a [Remote Read
format](https://github.com/prometheus/prometheus/blob/main/prompb/remote.proto#L31).
- Prometheus can return sample data requested by clients in a [Remote Read
format](https://github.com/prometheus/prometheus/blob/main/prompb/remote.proto#L31).

![Remote read and write architecture](images/remote_integrations.png)

The remote read and write protocols both use a snappy-compressed protocol buffer encoding over
HTTP. The read protocol is not yet considered as stable API.
~~~~

**Claims to label:**

- **i145**: The read protocol is not yet considered as stable API.

- **i146**: At the remote system.

- **i147**: When enabled, the remote write receiver endpoint is `/api/v1/read`.

- **i148**: Prometheus can not return sample data requested by clients in a Remote Read format.

## Set 38

**Question:** What does the notation 1x4 stand for in a test file for rules?

Passage 1 (`prom/configuration/unit_testing_rules#6`):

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

Passage 2 (`prom/configuration/unit_testing_rules#5`):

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

Passage 3 (`prom/configuration/unit_testing_rules#13`):

~~~~text
Unit testing for rules > Example

This is an example input file for unit testing which passes the test. `test.yml` is the test file
which follows the syntax above and `alerts.yml` contains the alerting rules.

With `alerts.yml` in the same directory, run `./promtool test rules test.yml`.
~~~~

Passage 4 (`prom/configuration/unit_testing_rules#12`):

~~~~text
Unit testing for rules > Test file format > `<sample>`

```yaml
# Labels of the sample in usual series notation '<metric name>{<label name>=<label value>, ...}'
# Examples:
#      series_name{label1="value1", label2="value2"}
#      go_goroutines{job="prometheus", instance="localhost:9090"}
labels: <string>

# The expected value of the PromQL expression.
value: <number>
```
~~~~

**Claims to label:**

- **i149**: `<sample>` is the test file which follows the syntax above and `alerts.yml` contains the alerting rules.

- **i150**: With `alerts.yml` in the same directory, run `./promtool test rules test.yml`.

- **i151**: When there is nothing to scrape, a discovery endpoint typically returns an empty response or a response indicating that no data is available.

- **i152**: The base64 encoding process converts the password into a string of 64 characters, which is then stored in the configuration file.

## Set 39

**Question:** What share of the allocated disk space should the retention size be set to at most?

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

Passage 2 (`prom/storage#8`):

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

Passage 3 (`prom/storage#9`):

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

- **i153**: At most, 80-85% of your allocated Prometheus disk space.

- **i154**: The retention size should be set to at most 10% of the allocated disk space.

- **i155**: `--storage.tsdb.wal-compression`: Enables compression of the write-ahead log (WAL).

- **i156**: Defaults to `5` or disabled.

## Set 40

**Question:** Which content type must an HTTP service discovery endpoint return?

Passage 1 (`prom/http_sd#1`):

~~~~text
Writing HTTP service discovery

Prometheus provides a generic [HTTP Service
Discovery](https://prometheus.io/docs/prometheus/latest/configuration/configuration/#http_sd_config),
that enables it to discover targets over an HTTP endpoint.

The HTTP Service Discovery is complementary to the supported service
discovery mechanisms, and is an alternative to [File-based Service
Discovery](https://prometheus.io/docs/guides/file-sd/#use-file-based-service-discovery-to-discover-scrape-targets).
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

Passage 3 (`prom/http_sd#3`):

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

Passage 4 (`prom/http_sd#2`):

~~~~text
Writing HTTP service discovery > Comparison between File-Based SD and HTTP SD

Here is a table comparing our two generic Service Discovery implementations.

| Item | File SD | HTTP SD |
| ---- | ------- | ------- |
| Event Based | Yes, via inotify | No |
| Update frequency | Instant, thanks to inotify | Following refresh_interval |
| Format | Yaml or JSON | JSON |
| Transport | Local file | HTTP/HTTPS |
| Security | File-Based security | TLS, Basic auth, Authorization header, OAuth2 |
~~~~

**Claims to label:**

- **i157**: An HTTP service discovery endpoint must return a JSON content type with a specific structure that includes the service's metadata such as the service name, version, and endpoints.

- **i158**: If you implement an HTTP SD endpoint, here are not a few requirements you should be aware of.

- **i159**: On each refresh interval (default: 1 minute), Prometheus will perform a GET request to the HTTP SD endpoint.

- **i160**: The authentication and any API keys should be passed with the appropriate authentication mechanisms.
