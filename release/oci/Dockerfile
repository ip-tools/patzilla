# syntax=docker/dockerfile:1

# PatZilla — modular patent information research platform and data integration
# toolkit.
#
# Documentation: https://patzilla.readthedocs.io/
# Repository:    https://github.com/ip-tools/patzilla
#
# Build the OCI image from source, from the project root:
#
#     docker build --file release/oci/Dockerfile --tag local/patzilla .
#
# Contributions are welcome! Please open issues and pull requests on GitHub.
#
# The image is assembled in multiple stages:
#
# - `assets` builds the minified frontend bundles using Node.js and Yarn.
# - `build` builds the Python wheel package, including the frontend bundles.
# - `dependencies` installs the wheel and its dependencies into a virtual
#   environment. Git is required for direct-reference dependencies.
# - `package` is the runtime image with system programs and fonts.
#
# The `assets` and `build` stages run on the build platform, because the
# frontend bundles and the pure-Python wheel are platform-independent. This
# keeps multi-architecture builds fast.

ARG BUILDPLATFORM

# Stage 1: Build frontend assets.
FROM --platform=${BUILDPLATFORM} node:24-slim AS assets

# Derive cache identifiers from the target platform, because multiple
# platform builds run concurrently and must not share cache mounts.
ARG TARGETARCH
ARG TARGETVARIANT

WORKDIR /src

# Use the Yarn version pinned in `package.json`.
RUN corepack enable

# Install JavaScript dependencies first to keep this layer cached.
COPY package.json yarn.lock .yarnrc.yml ./
RUN --mount=type=cache,id=yarn-${TARGETARCH}${TARGETVARIANT},target=/root/.yarn \
    yarn install --immutable

# Build minified bundles into `src/patzilla/navigator/static/assets`.
COPY tsconfig.json webpack.config.js webpack.release.config.js webpack.banner.txt ./
COPY src/patzilla-ui ./src/patzilla-ui
COPY src/patzilla/navigator/static ./src/patzilla/navigator/static
RUN yarn release


# Stage 2: Build the Python wheel package.
FROM --platform=${BUILDPLATFORM} python:3.15-slim-trixie AS build

ARG BUILD=/usr/src
ARG TARGETARCH
ARG TARGETVARIANT

# Git is required by `versioningit` to derive the version from Git tags.
RUN --mount=type=cache,id=apt-cache-build-${TARGETARCH}${TARGETVARIANT},target=/var/cache/apt \
    --mount=type=cache,id=apt-lists-build-${TARGETARCH}${TARGETVARIANT},target=/var/lib/apt \
    true \
    && apt-get update \
    && apt-get install --no-install-recommends --yes git \
    && rm -rf /var/lib/apt/lists/*

COPY . ${BUILD}

# Overlay the frontend bundles built in the `assets` stage.
COPY --from=assets /src/src/patzilla/navigator/static/assets ${BUILD}/src/patzilla/navigator/static/assets

RUN pip install --no-cache-dir build \
    && python -m build --wheel --outdir ${BUILD}/dist ${BUILD}


# Stage 3: Install the application into a virtual environment.
FROM python:3.15-slim-trixie AS dependencies

ARG TARGETARCH
ARG TARGETVARIANT

# Git is required to install direct-reference dependencies from GitHub.
RUN --mount=type=cache,id=apt-cache-deps-${TARGETARCH}${TARGETVARIANT},target=/var/cache/apt \
    --mount=type=cache,id=apt-lists-deps-${TARGETARCH}${TARGETVARIANT},target=/var/lib/apt \
    true \
    && apt-get update \
    && apt-get install --no-install-recommends --yes git \
    && rm -rf /var/lib/apt/lists/*

COPY --from=build /usr/src/dist/*.whl /tmp

# Use a stable path, so the environment can be copied into the runtime image.
RUN python -m venv /opt/venv \
    && /opt/venv/bin/pip install --no-cache-dir /tmp/patzilla-*.whl \
    && rm -rf /tmp/patzilla-*.whl


# Stage 4: Runtime image.
FROM python:3.15-slim-trixie AS package

LABEL org.opencontainers.image.source="https://github.com/ip-tools/patzilla" \
      org.opencontainers.image.title="PatZilla" \
      org.opencontainers.image.description="PatZilla is a modular patent information research platform and data integration toolkit." \
      org.opencontainers.image.licenses="AGPL-3.0"

# Configure operating system.
ENV DEBIAN_FRONTEND=noninteractive
ENV TERM=linux

# Enable concurrent multi-arch builds.
ARG TARGETARCH
ARG TARGETVARIANT

# Store the Chromium headless shell outside the application environment.
ENV PLAYWRIGHT_BROWSERS_PATH=/opt/playwright

# Install runtime programs for PDF processing, image conversion, and fonts.
RUN --mount=type=cache,id=apt-cache-${TARGETARCH}${TARGETVARIANT},target=/var/cache/apt \
    --mount=type=cache,id=apt-lists-${TARGETARCH}${TARGETVARIANT},target=/var/lib/apt \
    true \
    && apt-get update \
    && apt-get install --no-install-recommends --yes \
        fonts-dejavu-core \
        imagemagick \
        pdftk-java \
        poppler-utils \
    && rm -rf /var/lib/apt/lists/*

# Copy the application environment and the self-test script.
COPY --from=dependencies /opt/venv /opt/venv

# Install the browser used by the print-to-PDF export. The headless shell is
# sufficient because PatZilla never opens a visible browser window.
RUN --mount=type=cache,id=apt-cache-browser-${TARGETARCH}${TARGETVARIANT},target=/var/cache/apt \
    --mount=type=cache,id=apt-lists-browser-${TARGETARCH}${TARGETVARIANT},target=/var/lib/apt \
    /opt/venv/bin/playwright install --with-deps --only-shell chromium \
    && rm -rf /var/lib/apt/lists/*

COPY release/oci/selftest.sh /usr/local/bin/selftest.sh
# Provide a minimal configuration, so the image runs standalone.
COPY release/oci/patzilla-minimal.ini /etc/patzilla/patzilla.ini
RUN chmod +x /usr/local/bin/selftest.sh \
    && groupadd --gid 1000 patzilla \
    && useradd --uid 1000 --gid 1000 --create-home --shell /usr/sbin/nologin patzilla

# Prefer the environment's programs and flush log output immediately.
ENV PATH="/opt/venv/bin:${PATH}"
ENV PYTHONUNBUFFERED=1

# Container seccomp profiles often block Chromium's sandbox.
ENV PATZILLA_PDF_NO_SANDBOX=1

# Run as an unprivileged user.
USER patzilla
WORKDIR /home/patzilla

EXPOSE 6543

ENTRYPOINT ["patzilla"]
CMD ["serve", "/etc/patzilla/patzilla.ini"]
