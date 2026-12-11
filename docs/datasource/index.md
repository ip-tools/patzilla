(data-sources)=

# Data sources

PatZilla relies on a number of third-party services for accessing patent information.
Some primary data sources are obligatory, some are optional.

```{eval-rst}
.. list-table:: Data sources
   :header-rows: 1
   :widths: 7 7 7 7
   :stub-columns: 1

   *  -  Name
      -  About
      -  Setup
      -  Requirement

   *  -  EPO Open Patent Services (OPS)
      -  :ref:`datasource-epo-ops`
      -  :ref:`epo-ops-setup`
      -  Obligatory

   *  -  EPO Espacenet
      -  :ref:`datasource-epo-espacenet`
      -  --
      -  Optional

   *  -  DEPATISnet (DPMA)
      -  `DEPATISnet <https://depatisnet.dpma.de/DepatisNet/depatisnet?window=1&space=menu&content=index&action=index&switchToLang=en>`_
      -
      -  Optional

   *  -  IFI CLAIMS Patent Services
      -  :ref:`datasource-ifi-claims`
      -  :ref:`ifi-claims-setup`
      -  Optional

   *  -  MTC depa.tech api
      -  :ref:`datasource-mtc-depatech`
      -  :ref:`mtc-depatech-setup`
      -  Optional

   *  -  USPTO Open Data Portal
      -  :ref:`datasource-uspto`
      -  `USPTO API key <https://data.uspto.gov/apikey>`_
      -  Optional

```

```{toctree}
:hidden: true
:maxdepth: 1

epo-ops
epo-espacenet
ifi-claims
mtc-depatech
uspto
```
