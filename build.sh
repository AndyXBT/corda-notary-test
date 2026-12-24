#!/usr/bin/env bash
# Usage: build.sh <corda-runtime-os checkout> <dir with API jars> <kotlinc> <output dir>
set -euo pipefail
cd "$(dirname "$0")"
N="$1/notary-plugins"; A="$N/notary-plugin-non-validating"; CP=$(ls "$2"/*.jar | tr '\n' ':'); K="$3"; O="$4"
rm -rf "$O"; mkdir -p "$O"
kc() { out=$1; cp=$2; shift 2; "$K" -jvm-target 17 -no-reflect -nowarn -cp "$cp" -d "$O/$out" "$@"; }
kc contracts "$CP" contracts
kc common "$CP" "$N/notary-plugin-common/src/main"
kc api "$CP:$O/common" "$A/notary-plugin-non-validating-api/src/main"
kc client "$CP:$O/common:$O/api" "$A/notary-plugin-non-validating-client/src/main"
kc server "$CP:$O/common:$O/api" notary
kc flows "$CP:$O/contracts" flows
