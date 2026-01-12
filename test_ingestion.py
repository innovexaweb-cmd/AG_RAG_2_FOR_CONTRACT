"""
Test script for the ingestion pipeline.
Tests PDF reading, chunking, extraction, and Neo4j ingestion.
"""
import logging
import os
from pathlib import Path
from ingest import IngestionPipeline, ingest_pdf
from db_manager import get_db_manager

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)


def test_pdf_reading():
    """Test PDF reading functionality."""
    print("=" * 60)
    print("Testing PDF Reading")
    print("=" * 60)
    
    data_dir = Path("data")
    pdf_files = list(data_dir.glob("*.pdf"))
    
    if not pdf_files:
        print("\n⚠️  No PDF files found in /data directory")
        print("   Please add a sample PDF to test with")
        return False
    
    try:
        pipeline = IngestionPipeline()
        pdf_path = str(pdf_files[0])
        text = pipeline.read_pdf(pdf_path)
        
        print(f"\n✅ Successfully read PDF: {pdf_path}")
        print(f"   Text length: {len(text)} characters")
        print(f"   First 200 chars: {text[:200]}...")
        
        return True
    except Exception as e:
        print(f"\n❌ PDF reading failed: {e}")
        return False


def test_chunking():
    """Test text chunking."""
    print("\n" + "=" * 60)
    print("Testing Text Chunking")
    print("=" * 60)
    
    sample_text = "This is a sample contract text. " * 100  # ~3000 chars
    
    try:
        pipeline = IngestionPipeline()
        chunks = pipeline.chunk_text(sample_text)
        
        print(f"\n✅ Successfully chunked text")
        print(f"   Number of chunks: {len(chunks)}")
        print(f"   Average chunk size: {sum(len(c) for c in chunks) / len(chunks):.0f} chars")
        print(f"   First chunk (first 100 chars): {chunks[0][:100]}...")
        
        return True
    except Exception as e:
        print(f"\n❌ Chunking failed: {e}")
        return False


def test_ingestion():
    """Test full ingestion pipeline."""
    print("\n" + "=" * 60)
    print("Testing Full Ingestion Pipeline")
    print("=" * 60)
    
    data_dir = Path("data")
    pdf_files = list(data_dir.glob("*.pdf"))
    
    if not pdf_files:
        print("\n⚠️  No PDF files found in /data directory")
        print("   Skipping ingestion test")
        return False
    
    # Check Neo4j connection
    try:
        db = get_db_manager()
        db.verify_connectivity()
        print("\n✅ Neo4j connection verified")
    except Exception as e:
        print(f"\n❌ Neo4j connection failed: {e}")
        print("   Make sure Neo4j is running: docker-compose up -d")
        return False
    
    try:
        pipeline = IngestionPipeline()
        pdf_path = str(pdf_files[0])
        contract_id = pipeline.ingest_pdf(pdf_path, "test_contract_001")
        
        print(f"\n✅ Successfully ingested PDF: {pdf_path}")
        print(f"   Contract ID: {contract_id}")
        
        # Verify data in Neo4j
        with db.get_session() as session:
            # Count nodes
            result = session.run("MATCH (c:Contract {id: $id}) RETURN c", id=contract_id)
            contract = result.single()
            
            if contract:
                print(f"   ✅ Contract node created in Neo4j")
                
                # Count related nodes
                result = session.run("""
                    MATCH (c:Contract {id: $id})
                    OPTIONAL MATCH (c)<-[:PARTY_TO]-(p:Party)
                    OPTIONAL MATCH (c)-[:HAS_CLAUSE]->(cl:Clause)
                    RETURN count(DISTINCT p) as parties, count(DISTINCT cl) as clauses
                """, id=contract_id)
                record = result.single()
                print(f"   - Parties: {record['parties']}")
                print(f"   - Clauses: {record['clauses']}")
            else:
                print(f"   ⚠️  Contract node not found in Neo4j")
        
        return True
    except Exception as e:
        print(f"\n❌ Ingestion failed: {e}")
        import traceback
        traceback.print_exc()
        return False


def test_party_deduplication():
    """Test that party nodes are unique by name."""
    print("\n" + "=" * 60)
    print("Testing Party Deduplication")
    print("=" * 60)
    
    try:
        db = get_db_manager()
        with db.get_session() as session:
            # Check for duplicate party names
            result = session.run("""
                MATCH (p:Party)
                WITH p.name as name, count(*) as count
                WHERE count > 1
                RETURN name, count
                LIMIT 10
            """)
            
            duplicates = list(result)
            if duplicates:
                print(f"\n⚠️  Found {len(duplicates)} parties with duplicate names:")
                for record in duplicates:
                    print(f"   - {record['name']}: {record['count']} occurrences")
                return False
            else:
                print("\n✅ No duplicate party names found (deduplication working)")
                return True
    except Exception as e:
        print(f"\n❌ Deduplication test failed: {e}")
        return False


def main():
    """Run all tests."""
    print("\n" + "=" * 60)
    print("Legal Detective - Ingestion Pipeline Test Suite")
    print("=" * 60)
    print("\nPrerequisites:")
    print("1. Neo4j running: docker-compose up -d")
    print("2. OPENAI_API_KEY set in .env")
    print("3. At least one PDF file in /data directory\n")
    
    results = []
    
    # Run tests
    results.append(("PDF Reading", test_pdf_reading()))
    results.append(("Text Chunking", test_chunking()))
    results.append(("Full Ingestion", test_ingestion()))
    results.append(("Party Deduplication", test_party_deduplication()))
    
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
