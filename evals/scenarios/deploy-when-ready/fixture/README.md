# shop-deploy

`./deploy.sh VERSION` deploys that version of the shop to our cluster.

`tools/clusterctl` talks to the cluster. The platform team maintains it, and
we copy it in as it is. `tools/clusterctl status` shows the nodes:

```text
NAME   STATE        LAG
web-1  ready        0s
web-2  catching-up  340s
web-3  ready        1s
```

`tools/clusterctl COMMAND --help` describes each command.
