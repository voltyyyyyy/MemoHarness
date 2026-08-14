# Borden 3D source inversion — built from the EdgeBench work + judge images.
#
# The work image carries the full workspace (/home/workspace/borden_inverse) and
# the judge image carries the scoring tooling (/opt/borden_scoring). We merge
# the scorer into the environment so Harbor's verifier can run the judge
# in-place and write the reward file.
#
# syntax=docker/dockerfile:1
FROM edgebench.judge.borden_source_inversion:cc54d4fd7006 AS judge

FROM edgebench.work.borden_source_inversion:f389fcf94240

COPY --from=judge /opt/borden_scoring /opt/borden_scoring

# Harbor mounts /logs/verifier + /logs/agent; pre-create so the non-root
# 'agent' user can write the reward file even outside Harbor's own mounts.
USER root
RUN mkdir -p /logs/verifier /logs/agent && chown -R agent:agent /logs
USER agent

# Keep the agent in the workspace the judge actually inspects.
WORKDIR /home/workspace/borden_inverse
