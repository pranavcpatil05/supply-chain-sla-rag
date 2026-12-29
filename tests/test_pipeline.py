from app.db.database import get_order_with_vendor, list_vendor_names
from app.services.llm_engine import extract_entities, generate_sla_decision
from app.services.retrieval import retrieve_sla_clauses

def test_zero_cross_vendor_leakage():
    """Verify every retrieved chunk belongs strictly to the requested vendor."""
    query = "late delivery penalty rate, grace period, and cancellation trigger"
    vendors = list_vendor_names()

    print("\n=== 1. VENDOR ISOLATION TEST ===")
    for vendor in vendors:
        clauses = retrieve_sla_clauses(query, vendor_name = vendor, top_k = 3)
        assert len(clauses) > 0, f"No clauses returned for {vendor}"
        wrong = [c for c in clauses if c["vendor"] != vendor]
        assert len(wrong) == 0, f"Leakage detected for {vendor}: {wrong}"
        docs = sorted({c["doc_name"] for c in clauses})
        print(f"PASS | {vendor} -> {len(clauses)} clauses, docs={docs}")


def test_end_to_end_decisions():
    """Verify penalty & cancellation decisions across all 3 vendor branches."""
    test_cases = [
        {
            "query": "Bharat Express delayed Order #4092 by 4 days. Can we claim a penalty or cancel?",
            "expected_vendor": "Bharat Express Logistics",
            "expected_penalty": True,
            "expected_cancel": True,
        },
        {
            "query": "Check if Order #4101 from Sahyadri Packaging has any delay penalty.",
            "expected_vendor": "Sahyadri Packaging Pvt. Ltd.",
            "expected_penalty": False,
            "expected_cancel": False,
        },
        {
            "query": "What penalty applies if Deccan Freight delays Order #4105 by 6 days?",
            "expected_vendor": "Deccan Freight Carriers",
            "expected_penalty": True,
            "expected_cancel": True,
        },
    ]

    known_vendors = list_vendor_names()
    passed = 0

    print("\n=== 2. END-TO-END DECISION TEST ===")
    for idx, tc in enumerate(test_cases, start=1):
        entities = extract_entities(tc["query"], known_vendors)
        assert entities.order_id is not None, f"Case {idx}: missing order_id"

        order = get_order_with_vendor(entities.order_id)
        assert order is not None, f"Case {idx}: order #{entities.order_id} not found"

        clauses = retrieve_sla_clauses(tc["query"], order["vendor_name"], top_k=3)
        decision = generate_sla_decision(tc["query"], order, clauses)

        ok_vendor = decision.vendor_name == tc["expected_vendor"]
        ok_penalty = decision.penalty_eligible == tc["expected_penalty"]
        ok_cancel = decision.cancellation_eligible == tc["expected_cancel"]

        status = "PASS" if (ok_vendor and ok_penalty and ok_cancel) else "FAIL"
        if status == "PASS":
            passed += 1

        print(
            f"{status} | Case {idx} (Order #{decision.order_id}, {decision.vendor_name}) "
            f"| penalty={decision.penalty_eligible} (INR {decision.estimated_penalty_amount}) "
            f"| cancel={decision.cancellation_eligible} | citations={decision.clause_citations}"
        )

    print(f"\nScore: {passed}/{len(test_cases)} end-to-end cases passed.")


if __name__ == "__main__":
    test_zero_cross_vendor_leakage()
    test_end_to_end_decisions()

    