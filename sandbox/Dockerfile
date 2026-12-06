# Isolated Icarus worker for the live demo (L3; Q05 proposal LD-P19).
#
# Build only from this directory, so the repository is never sent to the daemon:
#     docker build --pull=false -t verilog-copilot-icarus-worker:1 sandbox/
# Building downloads the pinned base image and two pinned Debian packages. Runs
# never pull: the host launches the image by its local ID with --pull never and
# applies every isolation control at launch time (tools/isolation.py).
FROM debian@sha256:e67eeead736ff7bbe258ef088bff683635c561b1fcfefad0806c1df4ab49ce0e

RUN apt-get update \
 && apt-get install -y --no-install-recommends iverilog=11.0-1.1+b1 python3=3.11.2-1+b1 \
 && rm -rf /var/lib/apt/lists/* \
 && groupadd --gid 10001 worker \
 && useradd --uid 10001 --gid 10001 --no-create-home --home-dir /scratch --shell /usr/sbin/nologin worker \
 && mkdir -p /opt/worker /work/candidate /work/trusted /scratch

# Root-owned and read-only for the worker user.
COPY --chmod=0444 worker.py /opt/worker/worker.py

USER 10001:10001
WORKDIR /scratch
ENTRYPOINT ["/usr/bin/python3", "-I", "-S", "/opt/worker/worker.py"]
