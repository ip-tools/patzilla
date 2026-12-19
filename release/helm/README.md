# PatZilla Helm chart

Deploy PatZilla with a bundled MongoDB on Kubernetes or K3s.

```
helm upgrade --install patzilla release/helm \
  --namespace patzilla --create-namespace \
  --set credentials.existingSecret=patzilla-credentials
```

Create the `patzilla-credentials` Secret first. It uses the data source
credential keys documented in `docs/install/container/kubernetes.md`.

For the full installation guide, configuration reference, ingress example,
persistence notes, and upgrade instructions, see the [Kubernetes installation
documentation][docs].

[docs]: https://patzilla.readthedocs.io/en/latest/install/container/kubernetes.html
