
from langgraph.checkpoint.memory import InMemorySaver
from langgraph.graph import END, START, StateGraph

from docuflow.graph.routing import route_invoice_result
from docuflow.graph.state import InvoiceWorkflowState
from docuflow.nodes.human_review import human_review_node
from docuflow.nodes.process_invoice import process_invoice_node
from docuflow.nodes.review_pending import review_pending_node


def build_invoice_workflow(checkpointer=None):
    builder = StateGraph(InvoiceWorkflowState)

    builder.add_node("process_invoice", process_invoice_node)
    builder.add_node("review_pending", review_pending_node)
    builder.add_node("human_review", human_review_node)

    builder.add_edge(START, "process_invoice")

    builder.add_conditional_edges(
        "process_invoice",
        route_invoice_result,
        {
            "review_pending": "review_pending",
            "end": END,
        },
    )

    builder.add_edge("review_pending", "human_review")
    builder.add_edge("human_review", END)

    return builder.compile(checkpointer=checkpointer)


invoice_workflow = build_invoice_workflow(
    checkpointer=InMemorySaver(),
)
