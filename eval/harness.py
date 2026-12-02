import json
import sys
import os

# Ensure the project root is in the Python path
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from backend.models import Ticket, TriageResult
from backend.triage import triage_ticket, load_tickets, load_labels


def run_evaluation():
    """Run the full evaluation harness."""
    
    # Step 1: Load all 30 tickets
    print("=" * 60)
    print("Support Inbox Assistant - Evaluation Harness")
    print("=" * 60)
    print()
    
    tickets = load_tickets()
    print(f"Loaded {len(tickets)} tickets from data/tickets.json")
    
    # Step 2: Load the 17 labeled examples
    labels = load_labels()
    print(f"Loaded {len(labels)} labeled examples from data/labels.json")
    
    # Step 3: Process every ticket through the triage service
    print()
    print("Processing tickets through triage service...")
    print()
    
    predictions = []
    labeled_id_set = {l["id"] for l in labels}
    evaluated_labeled_ids = set()
    
    for ticket in tickets:
        result = triage_ticket(ticket.id, ticket)
        predictions.append({
            "id": result.id,
            "category": result.category,
            "priority": result.priority,
            "summary": result.summary,
            "suggested_reply": result.suggested_reply,
            "confidence": result.confidence,
            "escalate": result.escalate,
        })
        
        # Track which labeled tickets we've evaluated
        if ticket.id in labeled_id_set:
            evaluated_labeled_ids.add(ticket.id)
    
    print(f"Generated {len(predictions)} predictions (one per ticket)")
    print(f"Evaluated {len(evaluated_labeled_ids)} labeled tickets for metrics")
    print()
    
    # Step 4: Calculate metrics against labeled tickets
    # Category accuracy
    correct_categories = 0
    total_evaluated_categories = 0
    
    # Priority agreement
    correct_priorities = 0
    total_evaluated_priorities = 0
    
    for label in labels:
        if label["id"] in evaluated_labeled_ids:
            # Find the prediction for this ticket
            prediction = next(p for p in predictions if p["id"] == label["id"])
            
            total_evaluated_categories += 1
            if prediction["category"] == label["category"]:
                correct_categories += 1
            
            total_evaluated_priorities += 1
            if prediction["priority"] == label["priority"]:
                correct_priorities += 1
    
    category_accuracy = correct_categories / total_evaluated_categories if total_evaluated_categories > 0 else 0.0
    priority_agreement = correct_priorities / total_evaluated_priorities if total_evaluated_priorities > 0 else 0.0
    
    print("=" * 60)
    print("EVALUATION METRICS")
    print("=" * 60)
    print(f"Category accuracy: {category_accuracy:.4f} ({correct_categories}/{total_evaluated_categories})")
    print(f"Priority agreement: {priority_agreement:.4f} ({correct_priorities}/{total_evaluated_priorities})")
    print()
    
    # Step 5: Build the results object
    results = {
        "metrics": {
            "category_accuracy": round(category_accuracy, 4),
            "priority_agreement": round(priority_agreement, 4),
        },
        "predictions": predictions,
    }
    
    # Add additional useful metrics
    escalated_count = sum(1 for p in predictions if p["escalate"])
    low_confidence_count = sum(1 for p in predictions if p["confidence"] < 0.5)
    
    results["detailed_metrics"] = {
        "total_tickets": len(tickets),
        "predictions_generated": len(predictions),
        "escalated_count": escalated_count,
        "low_confidence_count": low_confidence_count,
        "evaluated_labeled_tickets": len(evaluated_labeled_ids),
    }
    
    # Step 6: Save results to eval/results.json
    output_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "results.json")
    with open(output_path, "w", encoding="utf-8") as f:
        json.dump(results, f, indent=2, ensure_ascii=False)
    
    print(f"Results saved to {output_path}")
    print()
    
    # Step 7: Create error analysis
    create_error_analysis(results, evaluated_labeled_ids, labels, tickets)
    
    return results


def create_error_analysis(results, evaluated_labeled_ids, labels, tickets):
    """Create the error analysis markdown file."""
    
    category_accuracy = results["metrics"]["category_accuracy"]
    priority_agreement = results["metrics"]["priority_agreement"]
    detailed = results.get("detailed_metrics", {})
    
    # Find misclassified tickets
    misclassified = []
    for label in labels:
        if label["id"] in evaluated_labeled_ids:
            prediction = next(p for p in results["predictions"] if p["id"] == label["id"])
            if prediction["category"] != label["category"]:
                misclassified.append({
                    "ticket_id": label["id"],
                    "true_category": label["category"],
                    "predicted_category": prediction["category"],
                    "true_priority": label["priority"],
                    "predicted_priority": prediction["priority"],
                    "confidence": prediction["confidence"],
                    "summary": prediction["summary"],
                })
    
    # Find tickets where fallback was used
    fallback_tickets = [p for p in results["predictions"] if p["confidence"] < 0.2]
    
    # Count by category
    category_counts = {}
    for p in results["predictions"]:
        cat = p["category"]
        category_counts[cat] = category_counts.get(cat, 0) + 1
    
    priority_counts = {}
    for p in results["predictions"]:
        pri = p["priority"]
        priority_counts[pri] = priority_counts.get(pri, 0) + 1
    
    # Count escalated
    escalated = [p for p in results["predictions"] if p["escalate"]]
    
    md = f"""# Support Inbox Assistant - Error Analysis

## Overall Evaluation Results

- **Category accuracy**: {category_accuracy:.4f}
- **Priority agreement**: {priority_agreement:.4f}
- **Total tickets evaluated**: {detailed.get('total_tickets', 0)}
- **Predictions generated**: {detailed.get('predictions_generated', 0)}
- **Escalated tickets**: {len(escalated)}
- **Low-confidence predictions**: {len(fallback_tickets)}

## Category Classification

| Category | Predicted Count |
|----------|----------------|
"""
    
    for cat, count in sorted(category_counts.items()):
        md += f"| {cat} | {count} |\n"
    
    md += "\n## Priority Distribution\n\n"
    md += "| Priority | Count |\n"
    md += "|----------|-------|\n"
    for pri, count in sorted(priority_counts.items()):
        md += f"| {pri} | {count} |\n"
    
    md += "\n## Category Misclassifications\n\n"
    
    if misclassified:
        md += "| Ticket | True Category | Predicted Category | True Priority | Pred Priority | Confidence | Summary |\n"
        md += "|--------|---------------|--------------------|---------------|---------------|------------|---------|\n"
        for m in misclassified:
            md += f"| {m['ticket_id']} | {m['true_category']} | {m['predicted_category']} | {m['true_priority']} | {m['predicted_priority']} | {m['confidence']:.2f} | {m['summary'][:60]}... |\n"
    else:
        md += "*No misclassifications to report*\n"
    
    md += "\n## Fallback Tickets (low confidence)\n\n"
    if fallback_tickets:
        md += f"{len(fallback_tickets)} tickets had low confidence (< 0.2) and used fallback behavior.\n"
        for t in fallback_tickets:
            md += f"- **{t['id']}**: confidence={t['confidence']:.2f}, category={t['category']}, priority={t['priority']}, escalate={t['escalate']}\n"
    else:
        md += "No tickets required fallback behavior.\n"
    
    num_labels = len(labels)
    md += "\n## Limitations\n\n"
    md += (
        f"- Only {num_labels} of {len(tickets)} tickets have ground-truth labels; metrics only evaluate these {num_labels}.\n"
        "- The label set may not cover every category evenly; a model can look stronger or weaker on a\n"
        "  category just because it has few labeled examples.\n"
        "- Prompt injection attempts (e.g., T-008) are handled by instructing the model to ignore embedded\n"
        "  instructions, but this isn't independently verified beyond checking the output stays valid JSON\n"
        "  with an allowed category.\n"
        "- Empty or very short ticket bodies (e.g. T-023, T-030) may result in lower-confidence predictions.\n"
        "- Results depend on the specific local model (LLM_MODEL); a different model will score differently.\n"
    )

    md += "\n## Potential Improvements\n\n"
    md += (
        "- Expand the labeled set, especially for underrepresented categories like 'security'.\n"
        "- Add category-specific few-shot examples to the prompt for the categories the model confuses most.\n"
        "- Route anything below a confidence threshold (e.g. 0.7) to mandatory human review rather than\n"
        "  just flagging it.\n"
        "- Track priority as an ordinal (not just exact match) so a near-miss (e.g. high vs. urgent) scores\n"
        "  partially instead of as a full miss.\n"
    )
    
    # Write the error analysis file
    analysis_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "error_analysis.md")
    with open(analysis_path, "w", encoding="utf-8") as f:
        f.write(md)
    
    print(f"Error analysis saved to {analysis_path}")


if __name__ == "__main__":
    results = run_evaluation()
    print()
    print("Evaluation complete!")