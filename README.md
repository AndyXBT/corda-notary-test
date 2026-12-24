# What does a Corda 5 non-validating notary receive?

A local, single-machine behaviour test of one claim: the non-validating notary protocol shows the notary
input state *references* and the *number* of outputs, not their contents. **Not a security audit.**

## Versions behind `results/`
Corda 5.2.2 combined worker (`release-5.2.2.0`, source commit `c3b8c8bf87c3a8d41545eb5e6c961f26a636ce11`), OpenJDK 17.0.21,
Kotlin 1.8.21, PostgreSQL 16.16, Ubuntu 24.04, 1 vCPU / about 4 GB RAM. File hashes: `results/versions.txt`.

## Steps to reproduce
Use a **disposable Ubuntu 24.04 VM, as root**. The scripts reset the `postgres` password, **drop every
non-system database role** and the `cordacluster` database, and leave a Corda worker running.
Ports 8888 and 5432 must be usable. The release files downloaded from GitHub total about 355 MB, plus a source clone.

```bash
apt-get update
apt-get install -y openjdk-17-jdk-headless postgresql libpostgresql-jdbc-java python3 python3-pip git curl unzip
pip install --break-system-packages cramjam
./run.sh      # several minutes
```
Stop the worker afterwards with `pkill -f corda-combined-worker`.

## What is different from a normal Corda setup
- **Notary server plugin:** built from R3's source with added logging (see `NOTICE`). It records the accessor values and the serialized payload. Protocol logic is unchanged. Client, API and common modules are built from unmodified source.
- **No Gradle/Maven:** CPKs are assembled by `make_cpk.py` and signed with a throwaway key.
- **JDBC driver:** Ubuntu's PostgreSQL jar is wrapped as an OSGi bundle (`setup/`).
- **Static network, all virtual nodes in one combined worker with a database message bus.**

## Method
Issue a loan state (random borrower, memo, amount) from Alice to Bob, transfer it, try to spend the same input again.
Corda's serialized data is Snappy-compressed, sometimes in nested layers, so every layer is unpacked before searching
(`unpack.py`). A raw byte search gives false "not found" results.

The **control** is a less filtered copy of the same transaction, built by the recipient and searched the same way.
The **database control** is the spent transaction id in the notary's uniqueness schema.

## Observed (`results/summary.txt`)
- The notary flow got input StateRefs, an output count, notary name and time window. `commands` and `signatories` were removed objects.
- Second spend of the same input: refused with an input state conflict.
- Borrower, memo, amount, state and command class names, and participants' ledger public keys were not found in any of the three payloads. All except the memo at issue (not searched in the control) were found in the control for the transfer.
- The contract package name `loan-contracts` **was** in the payload.
- The notary's uniqueness table `uniqueness_tx_details` stored `originator_x500_name` (Alice's name). Alice's name was not found in the payload itself.
- Borrower, memos and amount were not found in the three database schemas of the notary virtual node; they were in the participants' vault schemas.

## Limits
- "Not found" covers only the listed values and these encodings (UTF-8, 8-byte big-endian integer, DER key, SHA-256 of the key).
- Contract class name and the key-id and member-name searches in the payload had **no positive payload control**.
- Signatures: the test checked the required-signatory list and participant keys/key ids, not signature bytes.
- One machine and one process: this shows what the protocol passes to the notary virtual node, **not** isolation between organisations. The shared message bus and state schemas were not searched, nor were logs.
- Only the non-validating protocol, one contract, three transactions, no reference states, no notary cluster.
