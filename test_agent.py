"""
Test script for the agentic workflow.
Tests Cypher generation, execution, and answer synthesis.
"""
import logging
from agent import LegalContractAgent, query_contracts

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)


def test_agent_initialization():
    """Test agent initialization."""
    print("=" * 60)
    print("Testing Agent Initialization")
    print("=" * 60)
    
    try:
        agent = LegalContractAgent()
        print("\n✅ Agent initialized successfully")
        print(f"   Model: {agent.llm.model_name}")
        return True
    except Exception as e:
        print(f"\n❌ Agent initialization failed: {e}")
        return False


def test_cypher_generation():
    """Test Cypher query generation."""
    print("\n" + "=" * 60)
    print("Testing Cypher Query Generation")
    print("=" * 60)
    
    try:
        agent = LegalContractAgent()
        
        test_questions = [
            "Find all contracts involving Acme Corporation",
            "Which contracts have termination clauses?",
            "What contracts are governed by California law?",
            "Find parties in contracts with termination notice periods greater than 30 days"
        ]
        
        for question in test_questions:
            print(f"\n📝 Question: {question}")
            
            # Convert to proper message format
            from langchain_core.messages import HumanMessage
            state = {
                "messages": [HumanMessage(content=question)],
                "current_step": "start",
                "retrieved_docs": []
            }
            
            # Run generate_cypher node
            updated_state = agent.generate_cypher_node(state)
            
            # Extract Cypher query from updated state
            from langchain_core.messages import AIMessage
            ai_messages = [msg for msg in updated_state["messages"] if isinstance(msg, AIMessage)]
            cypher_found = False
            for msg in reversed(ai_messages):
                content = str(msg.content)
                if "Cypher query" in content:
                    print(f"   ✅ Generated Cypher query")
                    if "Generated Cypher query:" in content:
                        cypher = content.split("Generated Cypher query:")[1].strip()
                        # Remove code blocks
                        cypher = cypher.replace("```cypher", "").replace("```", "").strip()
                        print(f"   Query: {cypher[:100]}...")
                    cypher_found = True
                    break
            
            if not cypher_found:
                print(f"   ⚠️  Could not extract Cypher query from response")
        
        print("\n✅ Cypher generation test completed")
        return True
        
    except Exception as e:
        print(f"\n❌ Cypher generation test failed: {e}")
        import traceback
        traceback.print_exc()
        return False


def test_full_query():
    """Test full query workflow."""
    print("\n" + "=" * 60)
    print("Testing Full Query Workflow")
    print("=" * 60)
    
    # Check Neo4j connection first
    try:
        from db_manager import get_db_manager
        db = get_db_manager()
        db.verify_connectivity()
        print("\n✅ Neo4j connection verified")
    except Exception as e:
        print(f"\n❌ Neo4j connection failed: {e}")
        print("   Make sure Neo4j is running: docker-compose up -d")
        return False
    
    # Check if there's data in the graph
    try:
        with db.get_session() as session:
            result = session.run("MATCH (c:Contract) RETURN count(c) as count")
            record = result.single()
            contract_count = record["count"]
            
            if contract_count == 0:
                print("\n⚠️  No contracts found in Neo4j")
                print("   Please ingest some contracts first:")
                print("   python test_ingestion.py")
                return False
            
            print(f"\n✅ Found {contract_count} contract(s) in Neo4j")
    except Exception as e:
        print(f"\n❌ Error checking Neo4j data: {e}")
        return False
    
    try:
        agent = LegalContractAgent()
        
        # Test queries
        test_questions = [
            "How many contracts are in the database?",
            "List all parties in the contracts",
        ]
        
        for question in test_questions:
            print(f"\n📝 Question: {question}")
            print("   Processing...")
            
            answer = agent.query(question)
            
            print(f"\n   ✅ Answer generated:")
            print(f"   {answer[:200]}...")
        
        print("\n✅ Full query workflow test completed")
        return True
        
    except Exception as e:
        print(f"\n❌ Full query workflow test failed: {e}")
        import traceback
        traceback.print_exc()
        return False


def test_streaming():
    """Test streaming query execution."""
    print("\n" + "=" * 60)
    print("Testing Streaming Query Execution")
    print("=" * 60)
    
    try:
        agent = LegalContractAgent()
        question = "How many contracts are in the database?"
        
        print(f"\n📝 Question: {question}")
        print("   Streaming execution...\n")
        
        for state_update in agent.stream_query(question):
            for node_name, state in state_update.items():
                step = state.get("current_step", "unknown")
                print(f"   [{node_name}] Step: {step}")
                
                # Show retrieved docs count if available
                if "retrieved_docs" in state:
                    doc_count = len(state["retrieved_docs"])
                    if doc_count > 0:
                        print(f"   [{node_name}] Retrieved {doc_count} document(s)")
        
        print("\n✅ Streaming test completed")
        return True
        
    except Exception as e:
        print(f"\n❌ Streaming test failed: {e}")
        return False


def test_convenience_function():
    """Test the convenience function."""
    print("\n" + "=" * 60)
    print("Testing Convenience Function")
    print("=" * 60)
    
    try:
        question = "How many contracts are in the database?"
        answer = query_contracts(question)
        
        print(f"\n📝 Question: {question}")
        print(f"   ✅ Answer: {answer[:200]}...")
        
        return True
    except Exception as e:
        print(f"\n❌ Convenience function test failed: {e}")
        return False


def main():
    """Run all tests."""
    print("\n" + "=" * 60)
    print("Legal Detective - Agentic Workflow Test Suite")
    print("=" * 60)
    print("\nPrerequisites:")
    print("1. Neo4j running: docker-compose up -d")
    print("2. OPENAI_API_KEY set in .env")
    print("3. Contracts ingested in Neo4j (run test_ingestion.py first)\n")
    
    results = []
    
    # Run tests
    results.append(("Agent Initialization", test_agent_initialization()))
    results.append(("Cypher Generation", test_cypher_generation()))
    results.append(("Full Query Workflow", test_full_query()))
    results.append(("Streaming Execution", test_streaming()))
    results.append(("Convenience Function", test_convenience_function()))
    
    # Summary
    print("\n" + "=" * 60)
    print("Test Summary")
    print("=" * 60)
    for test_name, passed in results:
        status = "✅ PASSED" if passed else "❌ FAILED"
        print(f"{test_name}: {status}")
    
    all_passed = all(result[1] for result in results)
    return 0 if all_passed else 1


if __name__ == "__main__":
    exit(main())
