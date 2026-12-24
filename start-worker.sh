#!/usr/bin/env bash
# DESTRUCTIVE: resets the local PostgreSQL 'postgres' password, drops database cordacluster and all non-system roles.
W="$1"; cd "$W"; mkdir -p logs
pkill -f "[j]ar .*corda-combined-worker" && sleep 5
service postgresql start >/dev/null
su postgres -c "psql -q -c 'drop database if exists cordacluster with (force)'"
for r in $(su postgres -c "psql -tAc \"select rolname from pg_roles where rolname !~ '^(pg_|postgres)'\""); do su postgres -c "psql -q -c 'drop role if exists \"$r\"'" >/dev/null 2>&1; done
su postgres -c "psql -q -c \"alter user postgres password 'password'\" -c 'create database cordacluster'"
: > logs/corda.log
# The worker creates the role named by -ddatabase.user itself, using postgres/password.
setsid nohup /usr/lib/jvm/java-17-openjdk-amd64/bin/java -Xmx1800m -jar corda-combined-worker-5.2.2.0.jar \
  --instance-id=0 -mbus.busType=DATABASE -spassphrase=password -ssalt=salt \
  -ddatabase.user=cordaadmin -ddatabase.pass=password \
  -ddatabase.jdbc.url=jdbc:postgresql://localhost:5432/cordacluster \
  -ddatabase.jdbc.directory="$W/jdbc" > worker.log 2>&1 < /dev/null &
