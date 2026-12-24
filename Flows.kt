package notarytest.flows

import net.corda.v5.application.flows.*
import net.corda.v5.application.marshalling.JsonMarshallingService
import net.corda.v5.application.membership.MemberLookup
import net.corda.v5.application.messaging.FlowMessaging
import net.corda.v5.application.messaging.FlowSession
import net.corda.v5.application.serialization.SerializationService
import net.corda.v5.base.annotations.Suspendable
import net.corda.v5.base.types.MemberX500Name
import net.corda.v5.application.crypto.DigestService
import net.corda.v5.ledger.utxo.StateRef
import net.corda.v5.ledger.utxo.UtxoLedgerService
import notarytest.contracts.LoanClaim
import notarytest.contracts.ZzTransferClaimCommand
import java.time.Duration
import java.time.Instant
import java.util.Base64

data class IssueArgs(val peer: String = "", val borrower: String = "", val amount: Long = 0, val memo: String = "")
data class MoveArgs(val peer: String = "", val txId: String = "", val index: Int = 0, val memo: String = "")
data class InspectArgs(val txId: String = "")

@InitiatingFlow(protocol = "loan-issue")
class IssueFlow : ClientStartableFlow {
    @CordaInject lateinit var json: JsonMarshallingService
    @CordaInject lateinit var members: MemberLookup
    @CordaInject lateinit var messaging: FlowMessaging
    @CordaInject lateinit var ledger: UtxoLedgerService
    @CordaInject lateinit var notaries: net.corda.v5.ledger.common.NotaryLookup

    @Suspendable
    override fun call(requestBody: ClientRequestBody): String {
        val a = requestBody.getRequestBodyAs(json, IssueArgs::class.java)
        val peer = members.lookup(MemberX500Name.parse(a.peer))!!
        val owners = listOf(members.myInfo().ledgerKeys.first(), peer.ledgerKeys.first())
        val tx = ledger.createTransactionBuilder()
            .setNotary(notaries.notaryServices.single().name)
            .setTimeWindowUntil(Instant.now().plus(Duration.ofDays(1)))
            .addOutputState(LoanClaim(a.borrower, a.amount, a.memo, owners))
            .addCommand(ZzTransferClaimCommand())
            .addSignatories(owners)
            .toSignedTransaction()
        return ledger.finalize(tx, listOf(messaging.initiateFlow(peer.name))).transaction.id.toString()
    }
}

@InitiatedBy(protocol = "loan-issue")
class IssueResponder : ResponderFlow {
    @CordaInject lateinit var ledger: UtxoLedgerService
    @Suspendable
    override fun call(session: FlowSession) { ledger.receiveFinality(session) {} }
}

@InitiatingFlow(protocol = "loan-move")
class MoveFlow : ClientStartableFlow {
    @CordaInject lateinit var json: JsonMarshallingService
    @CordaInject lateinit var members: MemberLookup
    @CordaInject lateinit var messaging: FlowMessaging
    @CordaInject lateinit var ledger: UtxoLedgerService
    @CordaInject lateinit var digests: DigestService

    @Suspendable
    override fun call(requestBody: ClientRequestBody): String {
        val a = requestBody.getRequestBodyAs(json, MoveArgs::class.java)
        val source = ledger.findLedgerTransaction(digests.parseSecureHash(a.txId))!!
        val input = source.outputStateAndRefs[a.index]
        val old = input.state.contractState as LoanClaim
        val peer = members.lookup(MemberX500Name.parse(a.peer))!!
        val owners = old.participants
        val tx = ledger.createTransactionBuilder()
            .setNotary(input.state.notaryName)
            .setTimeWindowUntil(Instant.now().plus(Duration.ofDays(1)))
            .addInputState(input.ref)
            .addOutputState(LoanClaim(old.borrower, old.amount, a.memo, owners))
            .addCommand(ZzTransferClaimCommand())
            .addSignatories(owners)
            .toSignedTransaction()
        return ledger.finalize(tx, listOf(messaging.initiateFlow(peer.name))).transaction.id.toString()
    }
}

@InitiatedBy(protocol = "loan-move")
class MoveResponder : ResponderFlow {
    @CordaInject lateinit var ledger: UtxoLedgerService
    @Suspendable
    override fun call(session: FlowSession) { ledger.receiveFinality(session) {} }
}

/** Positive control, run by a participant: what it can read, and what a LESS filtered copy serializes to. */
class InspectFlow : ClientStartableFlow {
    @CordaInject lateinit var json: JsonMarshallingService
    @CordaInject lateinit var ledger: UtxoLedgerService
    @CordaInject lateinit var digests: DigestService
    @CordaInject lateinit var serializer: SerializationService

    @Suspendable
    override fun call(requestBody: ClientRequestBody): String {
        val id = digests.parseSecureHash(requestBody.getRequestBodyAs(json, InspectArgs::class.java).txId)
        val signed = ledger.findSignedTransaction(id)!!
        val state = ledger.findLedgerTransaction(id)!!.outputStateAndRefs.first().state.contractState as LoanClaim
        val full = ledger.filterSignedTransaction(signed)
            .withInputStates().withReferenceStates().withOutputStates().withCommands()
            .withSignatories().withNotary().withTimeWindow().build()
        return json.format(mapOf(
            "borrower" to state.borrower, "amount" to state.amount.toString(), "memo" to state.memo,
            "lessFilteredBytes" to Base64.getEncoder().encodeToString(serializer.serialize(full).bytes)
        ))
    }
}
