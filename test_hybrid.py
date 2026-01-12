"""
Test script for hybrid retrieval (Graph + Vector).
Tests the three evaluation queries specified in the requirements.
"""
import logging
from agent import LegalContractAgent, query_contracts
from db_manager import get_db_manager
from vector_store import get_vector_store

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)


def test_aggregation_query():
    """
    Test 1: Aggregation Query
    "How many contracts are governed by the state of New York?"
    GraphRAG counts relationships; Vector RAG fails to count accurately.
    """
    print("=" * 60)
    print("Test 1: Aggregation Query")
    print("=" * 60)
    
    question = "How many contracts are governed by the state of New York?"
    print(f"\n📝 Question: {question}")
    print("   Expected: GraphRAG should count relationships accurately")
    print("   Vector RAG limitation: Cannot count accurately\n")
    
    try:
        agent = LegalContractAgent()
        answer = agent.query(question)
        
        print(f"✅ Answer:\n{answer}\n")
        
        # Check if answer contains a number
        import re
        numbers = re.findall(r'\d+', answer)
        if numbers:
            print(f"   Found count: {numbers[0]}")
        
        return True
    except Exception as e:
        print(f"❌ Test failed: {e}")
        import traceback
        traceback.print_exc()
        return False


def test_multi_hop_query():
    """
    Test 2: Multi-hop Query
    "What is the termination notice period for the contract signed by 'Service Provider X'?"
    Requires hopping from Party -> Contract -> Clause.
    """
    print("\n" + "=" * 60)
    print("Test 2: Multi-hop Query")
    print("=" * 60)
    
    # First, check if we have a party named "Service Provider X" or similar
    try:
        db = get_db_manager()
        with db.get_session() as session:
            result = session.run("""
                MATCH (p:Party)
                RETURN p.name as name
                LIMIT 5
            """)
            parties = [record["name"] for record in result]
            
            if parties:
                # Use the first party found
                party_name = parties[0]
                question = f"What is the termination notice period for the contract signed by '{party_name}'?"
            else:
                question = "What is the termination notice period for contracts with termination clauses?"
                print("   ⚠️  No parties found, using generic query")
    except Exception as e:
        print(f"   ⚠️  Error checking parties: {e}")
        question = "What is the termination notice period for contracts with termination clauses?"
    
    print(f"\n📝 Question: {question}")
    print("   Expected: GraphRAG should traverse Party -> Contract -> Clause")
    print("   Vector RAG limitation: Cannot follow relationships\n")
    
    try:
        agent = LegalContractAgent()
        answer = agent.query(question)
        
        print(f"✅ Answer:\n{answer}\n")
        
        return True
    except Exception as e:
        print(f"❌ Test failed: {e}")
        import traceback
        traceback.print_exc()
        return False


def test_conflict_detection_query():
    """
    Test 3: Conflict Detection Query
    "Do we have any contracts with 'Vendor Y' that conflict with our standard 30-day payment term?"
    Requires comparing specific clause properties.
    """
    print("\n" + "=" * 60)
    print("Test 3: Conflict Detection Query")
    print("=" * 60)
    
    # First, check if we have vendors
    try:
        db = get_db_manager()
        with db.get_session() as session:
            result = session.run("""
                MATCH (p:Party {role: "Vendor"})
                RETURN p.name as name
                LIMIT 1
            """)
            vendors = [record["name"] for record in result]
            
            if vendors:
                vendor_name = vendors[0]
                question = f"Do we have any contracts with '{vendor_name}' that conflict with our standard 30-day payment term?"
            else:
                # Try any party
                result = session.run("""
                    MATCH (p:Party)
                    RETURN p.name as name
                    LIMIT 1
                """)
                parties = [record["name"] for record in result]
                if parties:
                    party_name = parties[0]
                    question = f"Do we have any contracts with '{party_name}' that conflict with our standard 30-day payment term?"
                else:
                    question = "Do we have any contracts that conflict with our standard 30-day payment term?"
                    print("   ⚠️  No parties found, using generic query")
    except Exception as e:
        print(f"   ⚠️  Error checking parties: {e}")
        question = "Do we have any contracts that conflict with our standard 30-day payment term?"
    
    print(f"\n📝 Question: {question}")
    print("   Expected: GraphRAG should compare clause properties")
    print("   Vector RAG limitation: Cannot compare structured properties\n")
    
    try:
        agent = LegalContractAgent()
        answer = agent.query(question)
        
        print(f"✅ Answer:\n{answer}\n")
        
        return True
    except Exception as e:
        print(f"❌ Test failed: {e}")
        import traceback
        traceback.print_exc()
        return False


def test_vector_fallback():
    """
    Test 4: Vector Fallback
    Test that vector search is used when Cypher fails or returns no results.
    """
    print("\n" + "=" * 60)
    print("Test 4: Vector Fallback")
    print("=" * 60)
    
    # Use a semantic query that might not work well with Cypher
    question = "What are the payment terms mentioned in the contracts?"
    print(f"\n📝 Question: {question}")
    print("   Expected: Should use vector search for semantic text matching\n")
    
    try:
        agent = LegalContractAgent()
        
        # Stream to see the workflow
        print("   Streaming workflow execution...")
        for state_update in agent.stream_query(question):
            for node_name, state in state_update.items():
                step = state.get("current_step", "unknown")
                use_fallback = state.get("use_vector_fallback", False)
                vector_results = state.get("vector_results", [])
                graph_results = state.get("retrieved_docs", [])
                
                print(f"   [{node_name}] Step: {step}")
                if use_fallback:
                    print(f"   [{node_name}] Using vector fallback")
                if vector_results:
                    print(f"   [{node_name}] Vector results: {len(vector_results)}")
                if graph_results:
                    print(f"   [{node_name}] Graph results: {len(graph_results)}")
        
        # Get final answer
        answer = agent.query(question)
        print(f"\n✅ Answer:\n{answer}\n")
        
        return True
    except Exception as e:
        print(f"❌ Test failed: {e}")
        import traceback
        traceback.print_exc()
        return False


def test_vector_store_stats():
    """Test vector store statistics."""
    print("\n" + "=" * 60)
    print("Vector Store Statistics")
    print("=" * 60)
    
    try:
        vector_store = get_vector_store()
        stats = vector_store.get_stats()
        
        print(f"\n📊 Vector Store Stats:")
        for key, value in stats.items():
            print(f"   {key}: {value}")
        
        return True
    except Exception as e:
        print(f"❌ Failed to get stats: {e}")
        return False


def main():
    """Run all hybrid retrieval tests."""
    print("\n" + "=" * 60)
    print("Legal Detective - Hybrid Retrieval Test Suite")
    print("=" * 60)
    print("\nPrerequisites:")
    print("1. Neo4j running: docker-compose up -d")
    print("2. OPENAI_API_KEY set in .env")
    print("3. Contracts ingested with vector indexing\n")
    
    # Check prerequisites
    try:
        db = get_db_manager()
        db.verify_connectivity()
        
        with db.get_session() as session:
            result = session.run("MATCH (c:Contract) RETURN count(c) as count")
            record = result.single()
            contract_count = record["count"]
            
            if contract_count == 0:
                print("⚠️  No contracts found in Neo4j")
                print("   Please ingest contracts first: python test_ingestion.py")
                return 1
            
            print(f"✅ Found {contract_count} contract(s) in Neo4j")
    except Exception as e:
        print(f"❌ Neo4j check failed: {e}")
        return 1
    
    results = []
    
    # Run evaluation tests
    results.append(("Aggregation Query", test_aggregation_query()))
    results.append(("Multi-hop Query", test_multi_hop_query()))
    results.append(("Conflict Detection", test_conflict_detection_query()))
    results.append(("Vector Fallback", test_vector_fallback()))
    results.append(("Vector Store Stats", test_vector_store_stats()))
    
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
