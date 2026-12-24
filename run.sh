#!/usr/bin/env bash
# Usage (root, disposable Ubuntu 24.04 VM): ./run.sh
# Downloads Corda 5.2.2 and Kotlin from GitHub, builds, deploys, tests. Results land in ./results
set -euo pipefail
ROOT="$(cd "$(dirname "$0")" && pwd)"; W="$ROOT/work"; mkdir -p "$W"; cd "$W"
export JAVA_HOME=/usr/lib/jvm/java-17-openjdk-amd64; J=$JAVA_HOME/bin
REL=https://github.com/corda/corda-runtime-os/releases/download/release-5.2.2.0
for f in corda-combined-worker-5.2.2.0.jar corda-cli-installer-5.2.2.0.zip; do
  [ -f "$f" ] || curl -sSfLO "$REL/$f"
  curl -sSfL "$REL/$f.sha256sum" | cut -c1-64 | grep -qx "$(sha256sum "$f" | cut -c1-64)" || { echo "checksum mismatch: $f"; exit 1; }
done
[ -d kotlinc ] || { curl -sSfLO https://github.com/JetBrains/kotlin/releases/download/v1.8.21/kotlin-compiler-1.8.21.zip; unzip -qo kotlin-compiler-1.8.21.zip; }
[ -d src-corda ] || git clone -q --depth 1 --branch release-5.2.2.0 https://github.com/corda/corda-runtime-os src-corda
mkdir -p cli lib ~/.corda/cli/plugins; unzip -oq corda-cli-installer-5.2.2.0.zip -d cli; cp cli/plugins/*.jar ~/.corda/cli/plugins/
python3 "$ROOT/setup/extract_libs.py" corda-combined-worker-5.2.2.0.jar lib
bash "$ROOT/setup/build-driver.sh" "$W"
bash "$ROOT/build.sh" "$W/src-corda" "$W/lib" "$W/kotlinc/bin/kotlinc" "$W/classes"
bash "$ROOT/package.sh" "$W/classes" "$W/cli/corda-cli.jar" "$W/pkg" > package.log 2>&1
bash "$ROOT/setup/start-worker.sh" "$W"
for i in $(seq 60); do sleep 5; [ "$(curl -sk -m 5 -o /dev/null -w '%{http_code}' -u admin:admin https://localhost:8888/api/v5_2/cpi)" = 200 ] && break; done
cd "$ROOT"; python3 deploy.py "$W/pkg"
rm -rf results; python3 test.py "$W/pkg" "$W/logs/corda.log"
{ echo "corda-runtime-os $(git -C "$W/src-corda" rev-parse HEAD)"; "$J/java" -version 2>&1 | head -1; su postgres -c 'psql -tAc "show server_version"'; sha256sum "$W"/*.jar "$W"/*.zip | sed "s#$W/##"; } > results/versions.txt
