from google.adk import Workflow, Runner
from google.adk.workflow import node, START
from google.adk.sessions.in_memory_session_service import InMemorySessionService
from google.genai import types
import json

# Import agent nodes
from adk_agents import intent_classifier_node, visual_search_node, admin_node, cost_node, chat_response_node

# Define the ADK 2.0 Workflow
search_agent_workflow = Workflow(
    name="ecommerce_visual_search_agent",
    edges=[
        (START, intent_classifier_node),
        (intent_classifier_node, visual_search_node),
        (visual_search_node, admin_node),
        (admin_node, cost_node),
        (cost_node, chat_response_node)
    ]
)

session_service = InMemorySessionService()

async def run_search_agent(user_message: str, image_base64: str = None, chat_history: list = [], top_k: int = 10, pipeline_option: str = "option_1") -> dict:
    """
    Executes the ADK search agent workflow and returns the populated state dictionary.
    """
    # Create unique session
    import uuid
    session_id = f"search_sess_{uuid.uuid4().hex[:8]}"
    
    # Initialize Runner
    runner = Runner(
        node=search_agent_workflow,
        session_service=session_service,
        auto_create_session=True
    )
    
    # Initial state payload
    input_state = {
        "user_message": user_message,
        "image_base64": image_base64,
        "chat_history": chat_history,
        "top_k": top_k,
        "session_id": session_id,
        "pipeline_option": pipeline_option
    }
    
    # Convert payload to types.Content for ADK Runner compatibility
    msg = types.Content(parts=[types.Part.from_text(text=json.dumps(input_state))])
    
    final_event = None
    # Run the workflow nodes sequentially
    for event in runner.run(user_id="user_customer", session_id=session_id, new_message=msg):
        final_event = event
        
    if final_event and final_event.output:
        return final_event.output
    else:
        return {
            "intent": "CHAT",
            "agent_reply": "I apologize, but the agent workflow did not produce a response.",
            "search_results": []
        }
