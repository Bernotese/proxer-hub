# Monitoring

One machine that collects the metrics and logs of all others and shows them, with Grafana, Prometheus and Loki.

Log in to Grafana as admin. Proxer generates the password before the installation: it is in the secret store under
`inputs/_app.<app>/admin_password`. It counts for the first start only. Later you change it in Grafana, and the entry in
the secret store keeps the old one.

The dashboards Machines and Logs are in the folder Proxer. They show this machine from the start. For every
further machine add the module Alloy and enter the addresses of this one: `http://192.0.2.10:9090` as Prometheus URL and
`http://192.0.2.10:3100` as Loki URL, with the IP address of this machine. In the baseline it is on all machines at once.
This machine may be one of them: here the app's own Alloy counts, not the one of the baseline.

Prometheus (port 9090) and Loki (port 3100) have no login. Whoever reaches these ports can read the metrics and logs
and send some of their own. Keep them inside your network. A DNS name with a proxy leads to Grafana only.

2 cores, 2 GB of memory and 20 GB of disk are enough to start with a few machines. More machines, more logs and a longer
time to keep them need more.

Removing the app takes all four programs off the machine. Metrics, logs, users and dashboards stay in /var/lib/prometheus,
/var/lib/loki and /var/lib/grafana. An app with the same id brings everything back.

If the machine has one of the modules prometheus, loki, grafana and alloy in its own module list, Proxer 0.25.0 and newer
can make it part of the app. Older versions cannot set up the app there.

- **Category:** Monitoring
- **Modules:** [prometheus](../../modules/prometheus), [loki](../../modules/loki), [grafana](../../modules/grafana), [alloy](../../modules/alloy)
- **Machine:** 2 cores, 2 GB of memory, 20 GB disk
- **More:** https://grafana.com/docs/grafana/latest/

## Questions

| Question | Key | Type | Default | Notes |
|---|---|---|---|---|
| Keep metrics for | `metrics_retention` | string | `"15d"` | A number with h, d, w or y, e.g. 15d or 1y Required. |
| Keep logs for | `logs_retention` | string | `"30d"` | A number with d, w or y. Empty = forever |
| Port of Grafana | `port` | int | `3000` |  |
