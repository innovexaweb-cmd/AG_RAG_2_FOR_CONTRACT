"""
Demo script to run the Legal Detective project.
Shows the complete workflow from ingestion to querying.
"""
import os
import sys
import logging
from pathlib import Path

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)

logger = logging.getLogger(__name__)


def check_dependencies():
    """Check if required dependencies are installed."""
    print("=" * 60)
    print("Checking Dependencies")
    print("=" * 60)
    
    required_packages = [
        'pydantic', 'langchain', 'langgraph', 'neo4j', 
        'openai', 'faiss', 'pypdf'
    ]
    
    missing = []
    for package in required_packages:
        try:
            __import__(package.replace('-', '_'))
            print(f"[OK] {package}")
        except ImportError:
            print(f"[X] {package} - NOT INSTALLED")
            missing.append(package)
    
    if missing:
        print(f"\n[!] Missing packages: {', '.join(missing)}")
        print("   Install with: pip install -r requirements.txt")
        return False
    
    print("\n[OK] All dependencies installed")
    return True


def check_environment():
    """Check environment variables."""
    print("\n" + "=" * 60)
    print("Checking Environment")
    print("=" * 60)
    
    from config import settings
    
    checks = {
        "OPENAI_API_KEY": settings.OPENAI_API_KEY,
        "NEO4J_URI": settings.NEO4J_URI,
        "NEO4J_USER": settings.NEO4J_USER,
    }
    
    all_ok = True
    for key, value in checks.items():
        if value:
            print(f"[OK] {key}: {'*' * 20} (set)")
        else:
            print(f"[X] {key}: NOT SET")
            all_ok = False
    
    if not all_ok:
        print("\n[!] Create a .env file with required variables")
        print("   See .env.example for template")
    
    return all_ok


def check_neo4j():
    """Check Neo4j connection."""
    print("\n" + "=" * 60)
    print("Checking Neo4j Connection")
    print("=" * 60)
    
    try:
        from db_manager import get_db_manager
        db = get_db_manager()
        db.verify_connectivity()
        print("[OK] Neo4j connection successful")
        
        # Check for data
        with db.get_session() as session:
            result = session.run("MATCH (c:Contract) RETURN count(c) as count")
            record = result.single()
            contract_count = record["count"]
            print(f"[OK] Found {contract_count} contract(s) in database")
            return True, contract_count > 0
    except Exception as e:
        print(f"[X] Neo4j connection failed: {e}")
        print("\n[!] To start Neo4j:")
        print("   docker compose up -d")
        print("   OR")
        print("   Use Neo4j Desktop or AuraDB")
        return False, False


def demo_extraction():
    """Demo entity extraction."""
    print("\n" + "=" * 60)
    print("Demo: Entity Extraction")
    print("=" * 60)
    
    sample_text = """
    SOFTWARE LICENSE AGREEMENT
    
    This Agreement is entered into on January 15, 2024, between 
    Acme Corporation ("Licensor") and Tech Solutions Inc. ("Licensee").
    
    TERMINATION: Either party may terminate this Agreement with 30 days 
    written notice. Upon termination, Licensee shall immediately cease 
    all use of the licensed software.
    
    This Agreement shall be governed by the laws of California.
    """
    
    try:
        from extraction import EntityExtractor
        
        print("\nExtracting entities from sample contract text...")
        extractor = EntityExtractor()
        result = extractor.extract(sample_text)
        
        print(f"\n[OK] Extraction successful!")
        print(f"   Parties: {len(result.parties)}")
        for party in result.parties:
            print(f"     - {party.name} ({party.role.value})")
        
        print(f"   Clauses: {len(result.clauses)}")
        for clause in result.clauses:
            print(f"     - {clause.type.value} (Risk: {clause.risk_level.value})")
        
        if result.contract:
            print(f"   Contract: {result.contract.title or 'N/A'}")
            print(f"   Jurisdiction: {result.contract.jurisdiction or 'N/A'}")
        
        return True
    except Exception as e:
        print(f"[X] Extraction failed: {e}")
        return False


def demo_vector_store():
    """Demo vector store."""
    print("\n" + "=" * 60)
    print("Demo: Vector Store")
    print("=" * 60)
    
    try:
        from vector_store import get_vector_store
        
        print("\nTesting vector store...")
        vector_store = get_vector_store()
        
        # Add sample clauses
        sample_clauses = [
            {
                'id': 'demo_1',
                'text_snippet': 'Either party may terminate this agreement with 30 days written notice.',
                'type': 'Termination',
                'risk_level': 'Medium',
                'contract_id': 'demo_contract'
            },
            {
                'id': 'demo_2',
                'text_snippet': 'Payment shall be made within 30 days of invoice date.',
                'type': 'Payment',
                'risk_level': 'Low',
                'contract_id': 'demo_contract'
            }
        ]
        
        vector_store.add_clauses(sample_clauses)
        print(f"[OK] Added {len(sample_clauses)} clauses to vector store")
        
        # Search
        results = vector_store.search("termination notice period", k=2)
        print(f"[OK] Vector search returned {len(results)} results")
        
        for i, doc in enumerate(results, 1):
            print(f"\n   Result {i}:")
            print(f"     Text: {doc.page_content[:80]}...")
            print(f"     Type: {doc.metadata.get('clause_type', 'N/A')}")
        
        return True
    except Exception as e:
        print(f"[X] Vector store failed: {e}")
        import traceback
        traceback.print_exc()
        return False


def demo_agent():
    """Demo agent querying."""
    print("\n" + "=" * 60)
    print("Demo: Agent Query")
    print("=" * 60)
    
    try:
        from agent import LegalContractAgent
        
        print("\nTesting agent query...")
        agent = LegalContractAgent()
        
        # Simple query
        question = "How many contracts are in the database?"
        print(f"\n   Question: {question}")
        
        answer = agent.query(question)
        print(f"\n[OK] Answer:\n   {answer}")
        
        return True
    except Exception as e:
        print(f"[X] Agent query failed: {e}")
        import traceback
        traceback.print_exc()
        return False


def main():
    """Run the complete demo."""
    print("\n" + "=" * 60)
    print("Legal Detective - Project Demo")
    print("=" * 60)
    print("\nThis demo will check the project setup and run key components.\n")
    
    results = []
    
    # Check dependencies
    deps_ok = check_dependencies()
    results.append(("Dependencies", deps_ok))
    
    if not deps_ok:
        print("\n[!] Please install missing dependencies first")
        return 1
    
    # Check environment
    env_ok = check_environment()
    results.append(("Environment", env_ok))
    
    if not env_ok:
        print("\n[!] Please set up environment variables")
        return 1
    
    # Check Neo4j
    neo4j_ok, has_data = check_neo4j()
    results.append(("Neo4j Connection", neo4j_ok))
    
    # Demo extraction (doesn't require Neo4j)
    extraction_ok = demo_extraction()
    results.append(("Entity Extraction", extraction_ok))
    
    # Demo vector store (doesn't require Neo4j)
    vector_ok = demo_vector_store()
    results.append(("Vector Store", vector_ok))
    
    # Demo agent (requires Neo4j)
    if neo4j_ok:
        agent_ok = demo_agent()
        results.append(("Agent Query", agent_ok))
    else:
        print("\n[!] Skipping agent demo (Neo4j not available)")
        results.append(("Agent Query", None))
    
    # Summary
    print("\n" + "=" * 60)
    print("Demo Summary")
    print("=" * 60)
    
    for test_name, result in results:
        if result is None:
            status = "[SKIP] SKIPPED"
        elif result:
            status = "[OK] PASSED"
        else:
            status = "[X] FAILED"
        print(f"{test_name}: {status}")
    
    # Next steps
    print("\n" + "=" * 60)
    print("Next Steps")
    print("=" * 60)
    
    if not neo4j_ok:
        print("\n1. Start Neo4j:")
        print("   docker compose up -d")
        print("   OR use Neo4j Desktop/AuraDB")
    
    if not has_data and neo4j_ok:
        print("\n2. Ingest contracts:")
        print("   python test_ingestion.py")
        print("   (Place PDF files in /data directory first)")
    
    if neo4j_ok and has_data:
        print("\n3. Run full tests:")
        print("   python test_hybrid.py")
        print("   python test_agent.py")
    
    print("\n[OK] Demo completed!")
    return 0


if __name__ == "__main__":
    exit(main())
