# Rebuild the CMPE 297 SRE incident demo

This repository contains synthetic fixtures and source, not the retired deployment's SQLite history or credentials. No command below provisions AWS or invokes a model unless you separately configure and enable the optional AWS service.

## Rehearse locally

Use Python 3.10 or newer, with no packages or keys:

```sh
python3 combined_demo.py
# In a second terminal, run the offline checks:
python3 -m unittest discover -s tests -v
```

Open the loopback URL printed by the launcher. Source trace **INC-012** and tracker **INC-004** belong to separate catalogs. The combined demo never invokes a model. For only the tracker, use `python3 incident_tracker.py --open`. To rehearse fresh without deleting anything, supply a new `--db` path. See [the tracker walkthrough](../DEMO_START_HERE.md).

## Render the private tracker for Lightsail

Use a full Git checkout containing the pinned asset revision, Python, Bash, and Apache's `htpasswd` (bcrypt support):

```sh
umask 077
scratch=$(mktemp -d)
python3 deploy/render_lightsail.py "$scratch/launch"
```

Rendering syntax-checks the bootstrap and checks the encoded launch-data size. It generates a new login password in a separate mode-0600 file. Neither output belongs in Git: launch data includes a bcrypt password verifier. Save the password securely, use the bootstrap as instance launch data, and remove temporary copies when done.

For an authorized deployment, choose an IPv4 Ubuntu 24.04 Lightsail instance with IMDSv2 and enough memory for package installation (the original used `nano_3_0` in Oregon). Allow only intended HTTP/HTTPS inbound; keep SSH closed unless you need an explicitly scoped management session. Nginx authenticates the HTTPS app; the Python listener stays on loopback. Bootstrap issues a short-lived IP certificate and configures renewal. Keep the AWS address stable during certificate issuance. For an optional DNS name, point only the new demo hostname to the new address and issue a separate name certificate. Confirm trusted HTTPS and the auth challenge before sharing the URL. Never reuse the old public IP, DNS target, or credentials.

Unchanged fixture/config files are downloaded by immutable revision and checked by SHA-256; edited allowlisted inputs are embedded. The app initializes fresh synthetic state. The combined demo is a separate local entry point, not part of the hosted tracker image.

## Optional managed AI bridge

```sh
python3 deploy/package_bedrock.py "$scratch/sre-bedrock-lambda.zip"
unzip -t "$scratch/sre-bedrock-lambda.zip"
```

- Deploy only if approved: Python 3.12 Lambda, `handler.handler`, 128 MB / 15 seconds, with a new `BRIDGE_SECRET` provisioned outside Git. The adapter uses the runtime's AWS SDK. Its execution role trusts Lambda and permits `bedrock:InvokeModel` only on the Nova Micro inference profile and its required destination model ARNs. Confirm current model and region support before enabling.
- Use an API Gateway **REST API** with regional endpoint and Lambda proxy integration for `POST /investigate`. Use a `demo` stage, a resource policy limiting calls to the tracker's current egress IP, and Lambda invocation permission scoped to the exact stage, verb and route. The old stage used 1 request/second with burst 2. Require the shared secret header in the handler and never log payloads or headers. The original client accepts only HTTPS execute-api endpoints in `us-west-2` and blocks redirects.
- Set `BEDROCK_DEMO_URL` and `BEDROCK_DEMO_SECRET` only in the tracker service's protected runtime configuration. The base service blocks non-loopback network access on purpose. For the optional bridge, use an explicitly scoped service egress path or a loopback relay that preserves the endpoint and authentication checks; never disable egress restrictions globally. The combined demo stays offline even if these variables exist.
- Verify the tracker returns its expected auth challenge, authenticated INC-004 cites the supplied evidence, INC-006 does not call the model, and a restart request is refused. This is a smoke check, not evaluation evidence. Keep any unrelated service unchanged.

The offline tests, launch render and ZIP integrity can all be checked without creating infrastructure. These checks are not a fresh AWS deployment.
