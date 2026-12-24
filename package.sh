#!/usr/bin/env bash
# Usage: package.sh <class dir> <corda-cli.jar> <out dir>. Signs everything with a throwaway key.
set -euo pipefail
cd "$(dirname "$0")"; B="$1"; CLI="$2"; O="$3"; J=/usr/lib/jvm/java-17-openjdk-amd64/bin
rm -rf "$O"; mkdir -p "$O/cpk/app" "$O/cpk/notary" "$O/jars"
"$J/keytool" -genkeypair -keystore "$O/sign.p12" -storepass changeit -alias testkey -keyalg EC -groupname secp256r1 -sigalg SHA256withECDSA -dname "CN=NotaryTest, O=Test, C=GB" -validity 30 >/dev/null 2>&1
"$J/keytool" -exportcert -rfc -keystore "$O/sign.p12" -storepass changeit -alias testkey -file "$O/signer.pem" >/dev/null 2>&1
"$J/keytool" -importcert -noprompt -keystore "$O/sign.p12" -storepass changeit -alias testcert -file "$O/signer.pem" >/dev/null 2>&1
python3 make_cpk.py "$B" "$O/jars"
for j in "$O"/jars/*.jar; do "$J/jarsigner" -keystore "$O/sign.p12" -storepass changeit -sigfile TEST "$j" testkey >/dev/null; done
cp "$O"/jars/{contracts,flows,client,api,common}.jar "$O/cpk/app/"; cp "$O"/jars/{server,api,common}.jar "$O/cpk/notary/"
cli() { "$J/java" -Dpf4j.pluginsDir="$HOME/.corda/cli/plugins" -jar "$CLI" "$@"; }
S=(--keystore "$O/sign.p12" --storepass changeit --key testkey)
cli mgm groupPolicy --name "CN=Alice, O=Alice, L=London, C=GB" --name "CN=Bob, O=Bob, L=London, C=GB" --name "CN=Notary, O=Notary, L=London, C=GB" --endpoint-protocol=1 --endpoint=http://localhost:1080 > "$O/GroupPolicy.json"
for k in app notary; do
  cli package create-cpb "$O"/cpk/$k/*.jar --cpb-name "loan-$k" --cpb-version 1.0 -f "$O/$k.cpb" "${S[@]}"
  cli package create-cpi --cpb "$O/$k.cpb" -g "$O/GroupPolicy.json" --cpi-name "loan-$k-cpi" --cpi-version 1.0 -f "$O/$k.cpi" "${S[@]}"
done
