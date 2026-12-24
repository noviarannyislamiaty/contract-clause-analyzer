"""Template-generated synthetic training snippets for the TF-IDF model.

The phrase pools below were written independently of the demo contracts so that
the demo contracts act as a held-out evaluation set.
"""

from __future__ import annotations

import random

HEADINGS = {
    "termination": ["Termination", "Termination Rights", "Ending the Agreement", "Early Termination", "Termination of Services"],
    "liability_cap": ["Limitation of Liability", "Liability Cap", "Limits on Liability", "Exclusion and Limitation of Liability", "Maximum Liability"],
    "indemnity": ["Indemnity", "Indemnification", "Indemnities", "Third Party Claims", "Defence of Claims"],
    "auto_renewal": ["Renewal", "Automatic Renewal", "Term and Renewal", "Renewal Term", "Evergreen Term"],
    "payment_terms": ["Payment", "Fees", "Invoicing and Payment", "Charges", "Price and Payment"],
    "governing_law": ["Governing Law", "Choice of Law", "Jurisdiction", "Law and Venue", "Disputes and Governing Law"],
    "confidentiality": ["Confidentiality", "Non-Disclosure", "Confidential Information", "Secrecy", "Protection of Information"],
    "ip": ["Intellectual Property", "Ownership", "IP Rights", "Licence and Ownership", "Work Product"],
    "other": ["Notices", "Force Majeure", "Assignment", "Severability", "Waiver", "Entire Agreement", "Counterparts", "Definitions", "Insurance", "Audit", "Subcontracting", "Relationship of the Parties"],
}

SENTENCES = {
    "termination": [
        "Either party may end this agreement by giving {n} days written notice.",
        "A party may terminate immediately if the other party becomes insolvent.",
        "The client may terminate for convenience at any time on notice.",
        "Upon termination all outstanding invoices become payable.",
        "Termination does not affect accrued rights of either party.",
        "The vendor may terminate if payment is overdue for more than {n} days.",
        "Either party may terminate for material breach not remedied within {n} days.",
        "Following termination the supplier shall return all customer materials.",
    ],
    "liability_cap": [
        "The total liability of either party shall not exceed the fees paid in the previous {n} months.",
        "Neither party shall be liable for loss of profits or indirect damages.",
        "The vendor's aggregate liability is capped at the contract value.",
        "Nothing limits liability for death or personal injury caused by negligence.",
        "In no event shall damages exceed the amount paid under the order.",
        "Liability for consequential loss is excluded to the extent permitted by law.",
        "The cap on liability applies in aggregate across all claims.",
    ],
    "indemnity": [
        "The supplier shall indemnify the client against third party infringement claims.",
        "Each party shall defend and hold harmless the other from losses caused by its negligence.",
        "The indemnified party must promptly notify the indemnifying party of any claim.",
        "The indemnifying party shall control the defence and settlement of the claim.",
        "The customer shall indemnify the vendor for misuse of the services.",
        "Indemnification obligations cover reasonable legal fees and costs.",
        "The indemnity shall not apply to claims caused by modifications made by the client.",
    ],
    "auto_renewal": [
        "This agreement will automatically renew for successive periods of {n} months.",
        "The subscription renews automatically unless cancelled {n} days before the renewal date.",
        "Renewal terms are on the same conditions unless the parties agree otherwise.",
        "Either party may prevent renewal by giving notice of non-renewal.",
        "The initial term is followed by automatic renewal terms of one year each.",
        "Prices may be adjusted at each renewal by the vendor.",
        "The contract continues on a rolling basis until a party opts out.",
    ],
    "payment_terms": [
        "Invoices are payable within {n} days of receipt.",
        "The client shall pay the fees monthly in advance.",
        "Late payments accrue interest at {n}% per annum.",
        "All fees are exclusive of value added tax.",
        "The supplier may suspend services if invoices remain unpaid.",
        "Payment shall be made by bank transfer in the invoiced currency.",
        "Disputed amounts must be notified before the due date.",
        "Expenses are reimbursed at cost against receipts.",
    ],
    "governing_law": [
        "This agreement is governed by the laws of the agreed jurisdiction.",
        "The courts of the chosen city have exclusive jurisdiction over any dispute.",
        "The parties submit to the non-exclusive jurisdiction of the courts.",
        "Disputes shall be resolved under the law of the state named below.",
        "Conflict of laws principles shall not apply.",
        "Any dispute shall first be referred to mediation before litigation.",
    ],
    "confidentiality": [
        "Each party shall keep the other party's confidential information secret.",
        "Confidential information may be disclosed only to employees with a need to know.",
        "The obligations of confidentiality survive for {n} years.",
        "Information already in the public domain is not confidential.",
        "The receiving party shall return or destroy confidential materials on request.",
        "Disclosure required by law is permitted after notice to the disclosing party.",
        "Neither party shall disclose the terms of this agreement.",
    ],
    "ip": [
        "All intellectual property rights in the deliverables belong to the client.",
        "The vendor retains ownership of its pre-existing materials and tools.",
        "The supplier grants a non-exclusive licence to use the software.",
        "Copyright in all reports shall vest in the customer on payment.",
        "Each party retains its background intellectual property.",
        "The client grants the vendor a licence to use its trade marks for the project.",
        "Any feedback may be used by the provider to improve its products.",
    ],
    "other": [
        "Notices shall be delivered by hand or sent by registered post.",
        "Neither party is liable for delay caused by events beyond its reasonable control.",
        "This agreement may not be assigned without prior written consent.",
        "If any provision is invalid the remaining provisions continue in force.",
        "A failure to enforce a right is not a waiver of that right.",
        "This document is the whole agreement between the parties.",
        "This agreement may be executed in any number of counterparts.",
        "Capitalised terms have the meanings set out in this clause.",
        "The supplier shall maintain adequate insurance cover.",
        "Nothing creates a partnership or agency between the parties.",
        "The provider may use subcontractors with the client's approval.",
        "The client may audit compliance once per year.",
    ],
}


def generate(n_per_class: int = 30, seed: int = 7) -> list[tuple[str, str]]:
    """Return a list of (text, label) pairs."""
    rng = random.Random(seed)
    rows: list[tuple[str, str]] = []
    for label in HEADINGS:
        for _ in range(n_per_class):
            heading = rng.choice(HEADINGS[label])
            k = rng.randint(2, 3)
            sents = rng.sample(SENTENCES[label], k=min(k, len(SENTENCES[label])))
            body = " ".join(s.format(n=rng.choice([7, 14, 30, 45, 60, 90, 12, 2, 3])) for s in sents)
            rows.append((f"{heading}. {body}", label))
    return rows
