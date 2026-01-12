"""
Test script for entity extraction functionality.
Demonstrates extraction from sample contract text.
"""
import logging
from extraction import EntityExtractor, extract_entities
from schema import ContractExtraction

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)

# Sample contract text for testing (focusing on CUAD requirements)
SAMPLE_CONTRACT_TEXT = """
SOFTWARE LICENSE AGREEMENT

This Software License Agreement ("Agreement") is entered into on January 15, 2024, 
between Acme Corporation, a Delaware corporation ("Licensor"), and Tech Solutions Inc., 
a California corporation ("Licensee").

1. EFFECTIVE DATE AND TERM
This Agreement shall become effective on January 15, 2024, and shall continue until 
January 15, 2025, unless earlier terminated in accordance with the provisions herein.

2. GOVERNING LAW
This Agreement shall be governed by and construed in accordance with the laws of the 
State of California, without regard to its conflict of law provisions.

3. TERMINATION
Either party may terminate this Agreement at any time by providing thirty (30) days 
written notice to the other party. Upon termination, Licensee shall immediately cease 
all use of the licensed software and return or destroy all copies.

4. TERMINATION FOR CAUSE
In the event of a material breach by either party, the non-breaching party may 
terminate this Agreement immediately upon written notice. Such termination shall not 
affect any rights or obligations accrued prior to the termination date.

5. PAYMENT TERMS
Licensee agrees to pay Licensor a license fee of $50,000 within 30 days of the 
effective date.
"""


def test_basic_extraction():
    """Test basic entity extraction."""
    print("=" * 60)
    print("Testing Basic Entity Extraction")
    print("=" * 60)
    
    try:
        extractor = EntityExtractor()
        result = extractor.extract(SAMPLE_CONTRACT_TEXT)
        
        print("\n📄 Contract Information:")
        if result.contract:
            print(f"  Title: {result.contract.title or 'N/A'}")
            print(f"  Effective Date: {result.contract.effective_date or 'N/A'}")
            print(f"  Expiration Date: {result.contract.expiration_date or 'N/A'}")
            print(f"  Jurisdiction: {result.contract.jurisdiction or 'N/A'}")
        else:
            print("  No contract information extracted")
        
        print(f"\n👥 Parties ({len(result.parties)}):")
        for party in result.parties:
            print(f"  - {party.name} ({party.role.value})")
        
        print(f"\n📋 Clauses ({len(result.clauses)}):")
        for clause in result.clauses:
            print(f"  - Type: {clause.type.value}")
            print(f"    Risk: {clause.risk_level.value}")
            print(f"    Text: {clause.text_snippet[:100]}...")
        
        print(f"\n🔍 Termination Clauses (CUAD Focus):")
        termination_clauses = [c for c in result.clauses if c.type.value == "Termination"]
        if termination_clauses:
            for i, clause in enumerate(termination_clauses, 1):
                print(f"\n  Termination Clause {i}:")
                print(f"    Risk Level: {clause.risk_level.value}")
                print(f"    Text: {clause.text_snippet}")
        else:
            print("  No termination clauses found")
        
        print("\n✅ Extraction test completed successfully!")
        return True
        
    except Exception as e:
        print(f"\n❌ Extraction test failed: {e}")
        import traceback
        traceback.print_exc()
        return False


def test_termination_focus():
    """Test termination clause extraction (CUAD focus)."""
    print("\n" + "=" * 60)
    print("Testing Termination Clause Extraction (CUAD Focus)")
    print("=" * 60)
    
    try:
        extractor = EntityExtractor()
        termination_clauses = extractor.extract_termination_clauses(SAMPLE_CONTRACT_TEXT)
        
        print(f"\nFound {len(termination_clauses)} Termination clause(s):")
        for i, clause in enumerate(termination_clauses, 1):
            print(f"\n  Clause {i}:")
            print(f"    Risk Level: {clause.risk_level.value}")
            print(f"    Text Snippet: {clause.text_snippet}")
        
        print("\n✅ Termination extraction test completed!")
        return True
        
    except Exception as e:
        print(f"\n❌ Termination extraction test failed: {e}")
        return False


def test_convenience_function():
    """Test the convenience function."""
    print("\n" + "=" * 60)
    print("Testing Convenience Function")
    print("=" * 60)
    
    try:
        result = extract_entities(SAMPLE_CONTRACT_TEXT)
        print(f"\n✅ Convenience function extracted:")
        print(f"  - {len(result.parties)} parties")
        print(f"  - {len(result.clauses)} clauses")
        return True
    except Exception as e:
        print(f"\n❌ Convenience function test failed: {e}")
        return False


def main():
    """Run all tests."""
    print("\n" + "=" * 60)
    print("Legal Detective - Entity Extraction Test Suite")
    print("=" * 60)
    print("\nMake sure:")
    print("1. OPENAI_API_KEY is set in your .env file")
    print("2. You have internet connectivity")
    print("3. You have sufficient API credits\n")
    
    results = []
    
    # Run tests
    results.append(("Basic Extraction", test_basic_extraction()))
    results.append(("Termination Focus", test_termination_focus()))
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
