"""
Agentic workflow using LangGraph for legal contract query answering.
Implements a state machine: Generate Cypher -> Execute Cypher -> Generate Answer
"""
import logging
from typing import TypedDict, List, Annotated, Literal
from langchain_core.messages import BaseMessage, HumanMessage, AIMessage, SystemMessage
from langchain_openai import ChatOpenAI
from langgraph.graph import StateGraph, END
from langgraph.graph.message import add_messages
from db_manager import get_db_manager
from vector_store import get_vector_store
from config import settings

logger = logging.getLogger(__name__)


# Neo4j Graph Schema (for Cypher generation)
GRAPH_SCHEMA = """
NODE LABELS AND PROPERTIES:
- Contract {
  id: string (unique identifier),
  title: string (optional),
  effective_date: string (optional),
  expiration_date: string (optional),
  jurisdiction: string (optional)
}
- Party {
  name: string (unique, normalized name),
  original_name: string (original name from document),
  role: string (PartyRole enum: Vendor, Client, Licensor, Licensee, Buyer, Seller, etc.)
}
- Clause {
  id: string (unique identifier),
  type: string (ClauseType enum: Termination, Payment, Liability, etc.),
  text_snippet: string (clause text excerpt),
  risk_level: string (RiskLevel enum: Low, Medium, High, Critical)
}
- Jurisdiction {
  name: string (unique, e.g., "California", "New York", "Delaware")
}

RELATIONSHIPS:
- (:Party)-[:PARTY_TO]->(:Contract)
- (:Contract)-[:HAS_CLAUSE]->(:Clause)
- (:Contract)-[:GOVERNED_BY]->(:Jurisdiction)
- (:Clause)-[:MENTIONS]->(:Party)

EXAMPLES:
- Find contracts involving a party: MATCH (p:Party {name: "Acme Corp"})-[:PARTY_TO]->(c:Contract) RETURN c
- Find termination clauses: MATCH (c:Contract)-[:HAS_CLAUSE]->(cl:Clause {type: "Termination"}) RETURN cl
- Find contracts by jurisdiction: MATCH (c:Contract)-[:GOVERNED_BY]->(j:Jurisdiction {name: "California"}) RETURN c
- Multi-hop: Find parties in contracts with termination clauses: 
  MATCH (p:Party)-[:PARTY_TO]->(c:Contract)-[:HAS_CLAUSE]->(cl:Clause {type: "Termination"}) RETURN DISTINCT p, c, cl
"""


class AgentState(TypedDict):
    """
    State for the agentic workflow.
    """
    messages: Annotated[List[BaseMessage], add_messages]
    current_step: str
    retrieved_docs: List[dict]
    vector_results: List[dict]
    use_vector_fallback: bool


class LegalContractAgent:
    """
    Agentic workflow for querying legal contracts using LangGraph.
    """
    
    def __init__(self):
        """Initialize the agent."""
        if not settings.OPENAI_API_KEY:
            raise ValueError("OPENAI_API_KEY must be set in environment variables")
        
        self.llm = ChatOpenAI(
            model=settings.LLM_MODEL,
            temperature=settings.LLM_TEMPERATURE,
            api_key=settings.OPENAI_API_KEY
        )
        self.db = get_db_manager()
        self.vector_store = get_vector_store()
        
        # Build the graph
        self.graph = self._build_graph()
        
        logger.info("LegalContractAgent initialized (Hybrid: Graph + Vector)")
    
    def _build_graph(self) -> StateGraph:
        """
        Build the LangGraph workflow with hybrid retrieval.
        
        Returns:
            Compiled StateGraph
        """
        workflow = StateGraph(AgentState)
        
        # Add nodes
        workflow.add_node("router", self.router_node)
        workflow.add_node("generate_cypher", self.generate_cypher_node)
        workflow.add_node("execute_cypher", self.execute_cypher_node)
        workflow.add_node("vector_search", self.vector_search_node)
        workflow.add_node("generate_answer", self.generate_answer_node)
        
        # Define edges
        workflow.set_entry_point("router")
        
        # Router decides: graph or vector
        workflow.add_conditional_edges(
            "router",
            self.should_use_graph,
            {
                "graph": "generate_cypher",
                "vector": "vector_search"
            }
        )
        
        # Graph path
        workflow.add_edge("generate_cypher", "execute_cypher")
        workflow.add_conditional_edges(
            "execute_cypher",
            self.check_cypher_results,
            {
                "success": "generate_answer",
                "fallback": "vector_search"
            }
        )
        
        # Vector path
        workflow.add_edge("vector_search", "generate_answer")
        
        # Final answer
        workflow.add_edge("generate_answer", END)
        
        return workflow.compile()
    
    def router_node(self, state: AgentState) -> AgentState:
        """
        Router node: Analyzes query and decides initial retrieval strategy.
        
        Args:
            state: Current agent state
            
        Returns:
            Updated state
        """
        logger.info("Routing query...")
        
        # Get the user question
        user_messages = [msg for msg in state["messages"] if isinstance(msg, HumanMessage)]
        if not user_messages:
            raise ValueError("No user message found in state")
        
        user_question = user_messages[-1].content.lower()
        
        # Heuristic: Use graph for structured queries (counts, relationships, specific entities)
        # Use vector for semantic/text-based queries
        graph_keywords = [
            "how many", "count", "which contracts", "find contracts",
            "governed by", "involving", "party", "jurisdiction"
        ]
        
        vector_keywords = [
            "what is", "explain", "describe", "tell me about",
            "similar", "like", "related to"
        ]
        
        graph_score = sum(1 for keyword in graph_keywords if keyword in user_question)
        vector_score = sum(1 for keyword in vector_keywords if keyword in user_question)
        
        # Default to graph for structured queries, vector for semantic
        use_graph = graph_score > vector_score or "how many" in user_question or "count" in user_question
        
        state["current_step"] = "routed"
        state["use_vector_fallback"] = False
        state["vector_results"] = []
        
        logger.info(f"Router decision: {'graph' if use_graph else 'vector'}")
        
        return state
    
    def should_use_graph(self, state: AgentState) -> str:
        """
        Conditional edge function: determines if we should use graph or vector.
        
        Args:
            state: Current state
            
        Returns:
            "graph" or "vector"
        """
        user_messages = [msg for msg in state["messages"] if isinstance(msg, HumanMessage)]
        if not user_messages:
            return "graph"
        
        user_question = user_messages[-1].content.lower()
        
        # Check for graph-friendly queries
        if any(keyword in user_question for keyword in ["how many", "count", "which contracts", "governed by"]):
            return "graph"
        
        # Default to graph for structured queries
        return "graph"
    
    def check_cypher_results(self, state: AgentState) -> str:
        """
        Check if Cypher query was successful and returned results.
        
        Args:
            state: Current state
            
        Returns:
            "success" if results found, "fallback" if empty or error
        """
        retrieved_docs = state.get("retrieved_docs", [])
        current_step = state.get("current_step", "")
        
        # Check if there was an error or no results
        if current_step == "cypher_error" or not retrieved_docs:
            logger.info("Cypher query failed or returned no results, falling back to vector search")
            state["use_vector_fallback"] = True
            return "fallback"
        
        logger.info(f"Cypher query successful with {len(retrieved_docs)} results")
        return "success"
    
    def generate_cypher_node(self, state: AgentState) -> AgentState:
        """
        Generate a Cypher query from the user's question.
        Includes the graph schema in the prompt.
        
        Args:
            state: Current agent state
            
        Returns:
            Updated state with Cypher query
        """
        logger.info("Generating Cypher query...")
        
        # Get the last user message
        user_messages = [msg for msg in state["messages"] if isinstance(msg, HumanMessage)]
        if not user_messages:
            raise ValueError("No user message found in state")
        
        user_question = user_messages[-1].content
        
        # System prompt with schema
        system_prompt = f"""You are a Neo4j Cypher query expert specializing in legal contract knowledge graphs.

Your task is to convert natural language questions about legal contracts into valid Cypher queries.

GRAPH SCHEMA:
{GRAPH_SCHEMA}

IMPORTANT RULES:
1. Always use MERGE or MATCH to find nodes
2. Use proper relationship directions (-> or <-)
3. Return relevant properties in the RETURN clause
4. Use DISTINCT when appropriate to avoid duplicates
5. For date comparisons, use string comparison or date functions
6. For text search, use CONTAINS or =~ (regex) operators
7. Always include the graph schema context in your reasoning

Return ONLY the Cypher query, no explanations, no markdown formatting, just the query.
"""
        
        user_prompt = f"""Convert this question into a Cypher query:

Question: {user_question}

Cypher Query:"""
        
        messages = [
            SystemMessage(content=system_prompt),
            HumanMessage(content=user_prompt)
        ]
        
        response = self.llm.invoke(messages)
        cypher_query = response.content.strip()
        
        # Remove markdown code blocks if present
        if cypher_query.startswith("```"):
            lines = cypher_query.split("\n")
            cypher_query = "\n".join(lines[1:-1]) if len(lines) > 2 else cypher_query
        cypher_query = cypher_query.replace("```cypher", "").replace("```", "").strip()
        
        logger.info(f"Generated Cypher query: {cypher_query}")
        
        # Update state
        state["messages"].append(AIMessage(content=f"Generated Cypher query:\n{cypher_query}"))
        state["current_step"] = "cypher_generated"
        state["retrieved_docs"] = []  # Will be populated in execute_cypher
        
        return state
    
    def execute_cypher_node(self, state: AgentState) -> AgentState:
        """
        Execute the Cypher query against Neo4j.
        
        Args:
            state: Current agent state
            
        Returns:
            Updated state with query results
        """
        logger.info("Executing Cypher query...")
        
        # Extract Cypher query from the last AI message
        ai_messages = [msg for msg in state["messages"] if isinstance(msg, AIMessage)]
        if not ai_messages:
            raise ValueError("No Cypher query found in state")
        
        # Get the query from the last AI message
        last_ai_msg = ai_messages[-1].content
        if "Generated Cypher query:" in last_ai_msg:
            cypher_query = last_ai_msg.split("Generated Cypher query:")[1].strip()
            # Remove code blocks if present
            cypher_query = cypher_query.replace("```cypher", "").replace("```", "").strip()
        else:
            # Fallback: try to extract query from message
            cypher_query = last_ai_msg.strip()
        
        try:
            # Execute query
            with self.db.get_session() as session:
                result = session.run(cypher_query)
                records = [dict(record) for record in result]
            
            logger.info(f"Query returned {len(records)} results")
            
            # Format results for the answer generation
            formatted_results = []
            for record in records:
                formatted_record = {}
                for key, value in record.items():
                    # Handle Neo4j node objects
                    if hasattr(value, 'id') and hasattr(value, 'labels') and hasattr(value, 'items'):
                        # It's a Node object
                        formatted_record[key] = {
                            "labels": list(value.labels),
                            "properties": dict(value.items())
                        }
                    elif hasattr(value, 'type') and hasattr(value, 'nodes'):
                        # It's a Relationship object
                        formatted_record[key] = {
                            "type": value.type,
                            "start": dict(value.start_node.items()) if hasattr(value, 'start_node') else None,
                            "end": dict(value.end_node.items()) if hasattr(value, 'end_node') else None,
                            "properties": dict(value.items())
                        }
                    else:
                        formatted_record[key] = value
                formatted_results.append(formatted_record)
            
            state["retrieved_docs"] = formatted_results
            state["current_step"] = "cypher_executed"
            
            # Add execution result to messages
            result_summary = f"Query executed successfully. Retrieved {len(formatted_results)} results."
            state["messages"].append(AIMessage(content=result_summary))
            
        except Exception as e:
            logger.error(f"Cypher execution failed: {e}", exc_info=True)
            error_msg = f"Error executing Cypher query: {str(e)}"
            state["retrieved_docs"] = []
            state["current_step"] = "cypher_error"
            state["messages"].append(AIMessage(content=error_msg))
        
        return state
    
    def vector_search_node(self, state: AgentState) -> AgentState:
        """
        Perform vector search on clause text chunks.
        
        Args:
            state: Current agent state
            
        Returns:
            Updated state with vector search results
        """
        logger.info("Performing vector search...")
        
        # Get the user question
        user_messages = [msg for msg in state["messages"] if isinstance(msg, HumanMessage)]
        if not user_messages:
            raise ValueError("No user message found in state")
        
        user_question = user_messages[-1].content
        
        try:
            # Search vector store
            results = self.vector_store.search(user_question, k=5)
            
            # Format results
            vector_results = []
            for doc in results:
                vector_results.append({
                    "text": doc.page_content,
                    "metadata": doc.metadata,
                    "clause_id": doc.metadata.get("clause_id", ""),
                    "clause_type": doc.metadata.get("clause_type", ""),
                    "risk_level": doc.metadata.get("risk_level", ""),
                    "contract_id": doc.metadata.get("contract_id", "")
                })
            
            logger.info(f"Vector search returned {len(vector_results)} results")
            
            state["vector_results"] = vector_results
            state["current_step"] = "vector_search_complete"
            
            # Add to messages
            result_summary = f"Vector search completed. Found {len(vector_results)} relevant clause(s)."
            state["messages"].append(AIMessage(content=result_summary))
            
        except Exception as e:
            logger.error(f"Vector search failed: {e}", exc_info=True)
            state["vector_results"] = []
            state["current_step"] = "vector_search_error"
            state["messages"].append(AIMessage(content=f"Vector search error: {str(e)}"))
        
        return state
    
    def generate_answer_node(self, state: AgentState) -> AgentState:
        """
        Generate a natural language answer from query results (graph or vector).
        
        Args:
            state: Current agent state
            
        Returns:
            Updated state with final answer
        """
        logger.info("Generating answer...")
        
        # Get the original user question
        user_messages = [msg for msg in state["messages"] if isinstance(msg, HumanMessage)]
        user_question = user_messages[-1].content if user_messages else "Unknown question"
        
        # Get query results (graph or vector)
        retrieved_docs = state.get("retrieved_docs", [])
        vector_results = state.get("vector_results", [])
        use_vector_fallback = state.get("use_vector_fallback", False)
        
        # Determine which results to use
        if use_vector_fallback or (not retrieved_docs and vector_results):
            # Use vector results
            logger.info("Using vector search results for answer generation")
            results_source = "vector search"
            results_data = vector_results
            
            system_prompt = """You are a legal contract analysis assistant. Your task is to provide clear, accurate answers to questions about legal contracts based on semantic search results from clause text.

Guidelines:
1. Answer the question directly and concisely
2. Use the retrieved clause text snippets to support your answer
3. If no results were found, clearly state that
4. Extract specific information from the clause text (e.g., notice periods, payment terms, dates)
5. Reference the clause type and risk level when relevant
6. Be precise about contract details, parties, dates, and clauses
"""
            
            user_prompt = f"""Question: {user_question}

Retrieved Clauses (from semantic search):
{vector_results}

Based on the retrieved clause text above, provide a clear and accurate answer to the question. Extract specific details like numbers, dates, and terms from the clause text."""
            
        else:
            # Use graph results
            logger.info("Using graph query results for answer generation")
            results_source = "graph query"
            
            # Get the Cypher query that was executed
            ai_messages = [msg for msg in state["messages"] if isinstance(msg, AIMessage)]
            cypher_query = ""
            for msg in reversed(ai_messages):
                if "Generated Cypher query:" in msg.content:
                    cypher_query = msg.content.split("Generated Cypher query:")[1].strip()
                    break
            
            system_prompt = """You are a legal contract analysis assistant. Your task is to provide clear, accurate answers to questions about legal contracts based on graph query results.

Guidelines:
1. Answer the question directly and concisely
2. Use the query results to support your answer
3. If no results were found, clearly state that
4. If results are found, provide specific details from the data
5. For multi-hop questions, explain the relationships found
6. Be precise about contract details, parties, dates, and clauses
7. For aggregation queries (counts, how many), provide the exact number
"""
            
            user_prompt = f"""Question: {user_question}

Cypher Query Executed:
{cypher_query}

Query Results:
{retrieved_docs}

Based on the query results above, provide a clear and accurate answer to the question."""
            results_data = retrieved_docs
        
        messages = [
            SystemMessage(content=system_prompt),
            HumanMessage(content=user_prompt)
        ]
        
        response = self.llm.invoke(messages)
        final_answer = response.content
        
        logger.info(f"Answer generated successfully using {results_source}")
        
        # Update state with final answer
        state["messages"].append(AIMessage(content=final_answer))
        state["current_step"] = "answer_generated"
        
        return state
    
    def query(self, question: str) -> str:
        """
        Execute a query through the agent workflow.
        
        Args:
            question: Natural language question about contracts
            
        Returns:
            Final answer as a string
        """
        logger.info(f"Processing query: {question}")
        
        # Initialize state
        initial_state: AgentState = {
            "messages": [HumanMessage(content=question)],
            "current_step": "start",
            "retrieved_docs": [],
            "vector_results": [],
            "use_vector_fallback": False
        }
        
        # Run the graph
        final_state = self.graph.invoke(initial_state)
        
        # Extract final answer
        ai_messages = [msg for msg in final_state["messages"] if isinstance(msg, AIMessage)]
        if ai_messages:
            return ai_messages[-1].content
        
        return "No answer generated."
    
    def stream_query(self, question: str):
        """
        Stream the execution of a query through the agent workflow.
        
        Args:
            question: Natural language question about contracts
            
        Yields:
            State updates as the workflow progresses
        """
        logger.info(f"Streaming query: {question}")
        
        initial_state: AgentState = {
            "messages": [HumanMessage(content=question)],
            "current_step": "start",
            "retrieved_docs": [],
            "vector_results": [],
            "use_vector_fallback": False
        }
        
        for state in self.graph.stream(initial_state):
            yield state


# Convenience function
def query_contracts(question: str) -> str:
    """
    Convenience function to query contracts.
    
    Args:
        question: Natural language question
        
    Returns:
        Answer string
    """
    agent = LegalContractAgent()
    return agent.query(question)
