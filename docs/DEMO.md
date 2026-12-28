# Short demo guide

1. Choose **Open demo workspace**. Visit **Agents**. Show Atlas and the two eligible calculators. New agents start at 50 and have no evidence.
2. On **New task**, leave the coordinator selected. Click **Run task**. The initial winner is determined by ID when evidence and load tie. In **Run history**, expand the discovery and assignment entries to see candidates and signed assignments.
3. Open **Inspect run evidence**. The audit baseline preceded the submitted result. S2 counted once, pending S3 was skipped and R1 reduced sales by ₹300. Verified net is ₹1,700. Return to **New task**, change the refund to ₹400 and rerun for ₹1,600.
4. Under **Attack lab**, run **Test identity** then **Test reviews**. Check the activity reasons and unchanged scores.
5. Run **Test recovery**. Only Decoy is available initially. Witness rejects ₹2,000. Read the Trust replay showing Decoy at 33.33 and Backup at 50.00 when available. The second attempt completes at ₹1,700. Lab identities are scoped to one run.
6. Start another sales run. Click **Stop** with the active run ID after assignment. Show the cancelled state and absence of new scoring for cancelled assignments.

## Original feature

**Where the idea came from:** A final score alone didn't make it obvious whether a verified failure actually changed who the coordinator would pick next under the same conditions.

Trust replay answers that question directly. It holds current availability and load fixed and compares the provider's previous and updated scores. It is a comparison under the displayed conditions, not a claim that availability was identical on both attempts.

For the finalist change, adjust the refund fixture in the interface or add a test covering a new ledger case. Re-run the relevant tests before demonstrating.
