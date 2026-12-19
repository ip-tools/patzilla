```{include} ../../resources.md
```

(install-kubernetes)=

# Installation with Kubernetes

## About

This part of the documentation covers running PatZilla on Kubernetes using the
Helm chart in `release/helm`. It uses [K3s] for the cluster, because K3s
provides a compact Kubernetes distribution with a built-in ingress controller
and storage provisioner.

Unlike the {ref}`Docker setup <install-docker>`, the chart also deploys MongoDB.
PatZilla uses MongoDB for user accounts, sessions, projects, usage metrics, and
the server-side cache. This enables the complete feature set, including
persistent projects and sign-in.

The chart deploys:

- A PatZilla Deployment with liveness and readiness probes.
- A single-node MongoDB StatefulSet with persistent storage and authentication.
- Services for PatZilla and MongoDB.
- A Secret with the generated PatZilla configuration, including the MongoDB
  connection URI.
- A Secret with data source credentials, either created from chart values or
  referenced from an existing Secret.
- An optional Ingress for K3s Traefik.

For a high-availability installation, disable the bundled MongoDB and point
PatZilla to an external MongoDB replica set.

## Prerequisites

- A Linux host with at least 2 CPU cores, 4 GB RAM, and 20 GB disk space.
- A DNS name for PatZilla when exposing it through an Ingress.
- `git`, `kubectl`, and Helm on the machine that manages the cluster.

The instructions below use a single-node K3s server. Multi-node clusters work
the same way with additional K3s agents.

## Install K3s

Install K3s using its installation script:

```
curl -sfL https://get.k3s.io | sh -
```

Copy the generated kubeconfig to your home directory and verify access:

```
mkdir -p ~/.kube
sudo install -m 0600 /etc/rancher/k3s/k3s.yaml ~/.kube/config
export KUBECONFIG=~/.kube/config
kubectl get nodes
```

K3s ships Traefik as ingress controller and `local-path` as the default
StorageClass, so no additional cluster components are required.

## Install Helm

Install Helm using your package manager or the official installation script:

```
curl -fsSL -o get_helm.sh https://raw.githubusercontent.com/helm/helm/main/scripts/get-helm-3
chmod 700 get_helm.sh
./get_helm.sh
helm version
```

## Get the chart

The Helm chart is part of the PatZilla repository and is not published as a
separate chart repository. Clone the sources and change into the repository
root:

```
git clone https://github.com/ip-tools/patzilla.git
cd patzilla
```

The chart resides in `release/helm`.

## Create the namespace

```
kubectl create namespace patzilla
```

All examples below use the `patzilla` namespace and a release named
`patzilla`.

## Configure data source credentials

The chart reads data source credentials from environment variables. Create a
Secret that contains the credentials for the data sources you want to use:

```
kubectl --namespace patzilla create secret generic patzilla-credentials \
  --from-literal=OPS_API_CONSUMER_KEY=... \
  --from-literal=OPS_API_CONSUMER_SECRET=...
```

Add the credentials for other data sources as needed:

| Secret key | Data source | Description |
| --- | --- | --- |
| `OPS_API_CONSUMER_KEY` | EPO/OPS | OPS consumer key |
| `OPS_API_CONSUMER_SECRET` | EPO/OPS | OPS consumer secret |
| `IFICLAIMS_API_URI` | IFI CLAIMS Direct | API base URL, e.g. `https://cdws21.ificlaims.com` |
| `IFICLAIMS_API_URI_JSON` | IFI CLAIMS Direct | JSON API base URL, required for claims and description full text |
| `IFICLAIMS_API_USERNAME` | IFI CLAIMS Direct | API username |
| `IFICLAIMS_API_PASSWORD` | IFI CLAIMS Direct | API password |
| `DEPATECH_API_URI` | MTC depa.tech | API base URL, e.g. `https://api.depa.tech` |
| `DEPATECH_API_USERNAME` | MTC depa.tech | API username |
| `DEPATECH_API_PASSWORD` | MTC depa.tech | API password |
| `USPTO_API_KEY` | USPTO Open Data Portal | API key |

Data sources without credentials stay unavailable. You can also let the chart
create the Secret from values, but keeping credentials in a Kubernetes Secret
is preferable. See {ref}`connect` for details about the individual data
sources.

## Install PatZilla

Install the chart and reference the credentials Secret:

```
helm upgrade --install patzilla release/helm \
  --namespace patzilla \
  --set credentials.existingSecret=patzilla-credentials
```

For repeatable deployments, put the settings into a `values.yaml` file instead:

```yaml
credentials:
  existingSecret: patzilla-credentials
```

Then install with:

```
helm upgrade --install patzilla release/helm \
  --namespace patzilla \
  --values values.yaml
```

Helm waits for the resources to be created. Check the rollout:

```
kubectl --namespace patzilla get pods,pvc,services
kubectl --namespace patzilla rollout status deployment/patzilla
```

The first start pulls the PatZilla and MongoDB images, creates the database
volume, and initializes the MongoDB root user. This can take a few minutes
depending on your network connection.

Run the chart's smoke test:

```
helm test patzilla --namespace patzilla
```

## Access PatZilla

Use a port forward for a quick check:

```
kubectl --namespace patzilla port-forward service/patzilla 6543:6543
```

Then visit <http://127.0.0.1:6543/navigator/> in your browser.

For permanent access, enable the Ingress. K3s Traefik uses ingress class
`traefik`:

```yaml
ingress:
  enabled: true
  className: traefik
  hosts:
    - host: patzilla.example.org
      paths:
        - path: /
          pathType: Prefix
```

Point the DNS name at the K3s node and apply the configuration:

```
helm upgrade --install patzilla release/helm \
  --namespace patzilla \
  --values values.yaml
```

To use TLS, create a certificate Secret and reference it from the Ingress:

```
kubectl --namespace patzilla create secret tls patzilla-tls \
  --cert=fullchain.pem \
  --key=privkey.pem
```

```yaml
ingress:
  enabled: true
  className: traefik
  hosts:
    - host: patzilla.example.org
      paths:
        - path: /
          pathType: Prefix
  tls:
    - secretName: patzilla-tls
      hosts:
        - patzilla.example.org
```

When serving through HTTPS, enable secure session cookies and set the public
base URL:

```yaml
patzilla:
  auth:
    sessionCookieSecure: true
    publicBaseUrl: https://patzilla.example.org
```

The public base URL is also required for passwordless email sign-in. Enabling
magic links additionally requires SMTP settings, which the chart does not
expose. Use `patzilla.extraConfig` to add an `[smtp]` section, or extend the
chart values.

## MongoDB

The bundled MongoDB runs as a single-replica StatefulSet with authentication.
The chart generates a random root password on first installation and stores it
in the `<fullname>-config` Secret. With the release name used here, show it
with:

```
kubectl --namespace patzilla get secret patzilla-config \
  --output=jsonpath='{.data.mongodb-root-password}' | base64 --decode
```

By default, MongoDB data is stored in an 8 Gi persistent volume using the
default StorageClass, which is `local-path` on K3s. Adjust the size and storage
class if needed:

```yaml
mongodb:
  persistence:
    size: 50Gi
    storageClass: local-path
```

The K3s `local-path` provisioner binds volumes to a single node. On
multi-node clusters, use a shared StorageClass or an external MongoDB.

The MongoDB root credentials are only applied when the database is initialized.
Changing `mongodb.auth.rootPassword` after installation does not change the
password in an existing database. Update the MongoDB user manually or recreate
the volume when rotating credentials. Use a password with URL-safe characters,
because it is embedded in a connection URI.

For an external MongoDB, disable the bundled instance and provide the
connection URIs:

```yaml
mongodb:
  enabled: false

externalMongodb:
  uri: mongodb://patzilla:password@mongo.example.org:27017/patzilla?authSource=admin
  cacheUri: mongodb://patzilla:password@mongo.example.org:27017/beaker.cache?authSource=admin
```

The `cacheUri` defaults to `uri` when omitted. For high-availability setups,
use an external MongoDB replica set and a backup strategy. See
{ref}`mongodb-backup` for a starting point.

## Configure PatZilla

Show all available settings with:

```
helm show values release/helm
```

The most important chart settings are:

| Value | Default | Description |
| --- | --- | --- |
| `image.repository` | `ghcr.io/ip-tools/patzilla` | PatZilla image |
| `image.tag` | chart `appVersion` | Image tag, e.g. `0.170.0` |
| `replicaCount` | `1` | Number of PatZilla pods |
| `service.port` | `6543` | Service and application port |
| `patzilla.datasources` | `ops, depatisnet, espacenet, ificlaims, depatech, uspto` | Enabled data sources |
| `patzilla.auth.sessionCookieSecure` | `false` | Mark session cookies as secure, enable behind HTTPS |
| `patzilla.auth.publicBaseUrl` | empty | Public URL for links in emails |
| `credentials.existingSecret` | empty | Existing Secret with data source credentials |
| `mongodb.enabled` | `true` | Deploy MongoDB with PatZilla |
| `mongodb.persistence.size` | `8Gi` | MongoDB volume size |
| `mongodb.auth.rootPassword` | generated | MongoDB root password |
| `externalMongodb.uri` | empty | External MongoDB URI when MongoDB is disabled |

Add custom INI settings with `patzilla.extraConfig`. Its content is appended to
the generated configuration file:

```yaml
patzilla:
  extraConfig: |
    [smtp]
    hostname = smtp.example.org
    port = 587
    tls = true
    username = ...
    password = ...
```

## Upgrade

Pull the latest sources and upgrade the release:

```
git pull
helm upgrade patzilla release/helm \
  --namespace patzilla \
  --values values.yaml
```

Pin `image.tag` to a release version for reproducible deployments. The default
`latest` tag follows the most recent published image. Use `helm history` and
`helm rollback` to inspect and revert releases.

The chart mounts the generated configuration from a Secret. Changes to chart
values are applied by `helm upgrade`, but the application reads the file only at
startup. Restart the deployment after changing configuration or credentials:

```
kubectl --namespace patzilla rollout restart deployment/patzilla
```

## Uninstall

Remove the release:

```
helm uninstall patzilla --namespace patzilla
```

StatefulSet volume claims are not deleted by Helm. Remove them explicitly after
taking a backup, then delete the namespace:

```
kubectl --namespace patzilla get pvc
kubectl --namespace patzilla delete pvc \
  --selector=app.kubernetes.io/instance=patzilla
kubectl delete namespace patzilla
```

## Troubleshooting

Inspect pod status, events, and logs:

```
kubectl --namespace patzilla get pods
kubectl --namespace patzilla describe pod --selector=app.kubernetes.io/name=patzilla
kubectl --namespace patzilla logs deployment/patzilla
kubectl --namespace patzilla logs statefulset/patzilla-mongodb
```

- A MongoDB pod stuck in `Pending` usually indicates a missing or unsupported
  StorageClass. Check `kubectl get storageclass` and the volume claim events.
- An Ingress returning 404 usually indicates a host name mismatch between the
  Ingress rule and the request. Verify the `Host` header and the Traefik service.
- Missing or incomplete data source credentials show up as warnings in the
  PatZilla logs. Verify the Secret keys and restart the deployment after
  updating the Secret.
- The PatZilla pod must be able to read the configuration Secret. The chart
  sets `fsGroup: 1000` for this purpose. Keep the pod security context when
  overriding it.

[K3s]: https://k3s.io/
