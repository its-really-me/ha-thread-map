#!/usr/bin/env bash
# Copy custom_components/thread_map into a Home Assistant pod on Kubernetes via ssh – for testing without HACS.
#
#   scripts/deploy-k8s.sh <ssh-host> [namespace] [deployment] [container]
#
# Defaults: namespace homeassistant, deployment home-assistant, container home-assistant.
# Python changes need a Home Assistant restart afterwards; frontend changes only a browser reload
# (the module URL carries the version, raise it in manifest.json to bypass caches).
set -euo pipefail

HOST=${1:?usage: $0 <ssh-host> [namespace] [deployment] [container]}
NS=${2:-homeassistant}
DEPLOY=${3:-home-assistant}
CONTAINER=${4:-home-assistant}
cd "$(dirname "$0")/.."

# COPYFILE_DISABLE: no macOS ._ files in the archive
COPYFILE_DISABLE=1 tar --exclude=__pycache__ -C custom_components -czf - thread_map |
  ssh "$HOST" "kubectl -n '$NS' exec -i 'deploy/$DEPLOY' -c '$CONTAINER' -- sh -c '
    set -e
    cd /config/custom_components 2>/dev/null || { mkdir -p /config/custom_components; cd /config/custom_components; }
    rm -rf thread_map.new && mkdir thread_map.new
    tar -xzf - -C thread_map.new
    rm -rf thread_map && mv thread_map.new/thread_map thread_map && rmdir thread_map.new
    grep -o \"\\\"version\\\": \\\"[^\\\"]*\\\"\" thread_map/manifest.json'"
echo "copied to $DEPLOY in $NS"
