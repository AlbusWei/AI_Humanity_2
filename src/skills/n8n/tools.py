from langchain_core.tools import tool

@tool
def n8n_invoke(workflow_id: str, data: str) -> str:
    """
    Invokes a deployed N8N workflow.
    Args:
        workflow_id: ID of the workflow
        data: JSON string payload
    """
    # Implementation placeholder
    return f"Invoked N8N workflow {workflow_id}"

@tool
def n8n_create_workflow(spec: str) -> str:
    """
    Creates a new N8N workflow.
    """
    return "Workflow created (mock)"
