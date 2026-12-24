package notarytest.contracts

import net.corda.v5.base.annotations.CordaSerializable
import net.corda.v5.ledger.utxo.*
import net.corda.v5.ledger.utxo.transaction.UtxoLedgerTransaction
import java.security.PublicKey

@BelongsToContract(LoanClaimContract::class)
class LoanClaim(val borrower: String, val amount: Long, val memo: String, val owners: List<PublicKey>) : ContractState {
    override fun getParticipants(): List<PublicKey> = owners
}

/** Named distinctively so that it can be searched for in what the notary receives. */
class ZzTransferClaimCommand : Command

class LoanClaimContract : Contract {
    override fun verify(transaction: UtxoLedgerTransaction) {}
}
