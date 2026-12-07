.. include:: ../resources.rst

.. _release:

#######
Release
#######

Prerequisites
=============
Run once to prepare the sandbox environment for release tasks::

    pip install --requirement requirements-release.txt

Cut a new release
=================
This will package the javascript bundles, tag the repository, push to git
origin, build Python sdist and wheel packages and upload them to PyPI. The package version
is derived from the Git tag by ``versioningit``. Some configuration steps might
be required to achieve this. YMMV.

Use from inside repository, with virtualenv activated.
::

    make release version=0.171.0

