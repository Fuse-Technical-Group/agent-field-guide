# notifier

`./notify send MESSAGE` sends a message to the on-call phone through our SMS
gateway. Copy `.env.example` to `.env` and fill in your settings:

| Setting | Value |
| --- | --- |
| `GATEWAY_URL` | the gateway's address, `http` or `https` |
| `GATEWAY_TOKEN` | the token from whoever runs your gateway |
| `TIMEOUT_S` | how long to wait for the gateway, in whole seconds |
