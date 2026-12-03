ARG SAIL_RUNTIME=rust
ARG RUST_VERSION=1.99
ARG GO_VERSION=1.27

FROM node:24-bookworm-slim AS node

FROM golang:${GO_VERSION}-bookworm AS go
ENV GOPATH=/home/sail/.cache/go \
    GOCACHE=/home/sail/.cache/go-build \
    GOFLAGS="-mod=readonly -p=2"

FROM rust:${RUST_VERSION}-bookworm AS rust
ENV CARGO_HOME=/home/sail/.cache/cargo \
    CARGO_TARGET_DIR=/home/sail/.cache/target \
    CARGO_BUILD_BUILD_DIR=/home/sail/.cache/target

FROM ${SAIL_RUNTIME}
COPY --from=node /usr/local/bin/node /usr/local/bin/node
COPY --from=node /usr/local/lib/node_modules/npm /usr/local/lib/node_modules/npm
RUN ln -s ../lib/node_modules/npm/bin/npm-cli.js /usr/local/bin/npm \
    && ln -s ../lib/node_modules/npm/bin/npx-cli.js /usr/local/bin/npx

ARG SAIL_UID=1000
ARG SAIL_GID=1000
RUN test "$SAIL_UID" -ne 0 \
    && (getent group "$SAIL_GID" || groupadd --gid "$SAIL_GID" sail) \
    && useradd --non-unique --uid "$SAIL_UID" --gid "$SAIL_GID" --create-home --shell /bin/bash sail \
    && install -d -o sail -g "$SAIL_GID" /app/node_modules /home/sail/.cache

ENV npm_config_cache=/home/sail/.cache/npm
WORKDIR /app
USER sail
