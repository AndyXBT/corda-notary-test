#!/usr/bin/env bash
# Ubuntu's PostgreSQL JDBC jar is not an OSGi bundle; add a tiny activator and bundle headers.
set -euo pipefail
S="$(cd "$(dirname "$0")" && pwd)"; W="$1"; B=/usr/lib/jvm/java-17-openjdk-amd64/bin; PG=/usr/share/java/postgresql-42.7.2.jar
rm -rf "$W/shim" "$W/jdbc"; mkdir -p "$W/shim/out" "$W/jdbc"; cd "$W/shim"
unzip -oqj "$W/corda-combined-worker-5.2.2.0.jar" bundles/org.osgi.service.jdbc-1.1.0.jar -d .
unzip -oq "$W/corda-combined-worker-5.2.2.0.jar" 'org/osgi/framework/*' -d fw
"$B/javac" -d out -cp "$PG:org.osgi.service.jdbc-1.1.0.jar:fw" "$S/PgActivator.java"
cp "$PG" "$W/jdbc/"; "$B/jar" ufm "$W/jdbc/postgresql-42.7.2.jar" "$S/MANIFEST.MF" -C out PgActivator.class
