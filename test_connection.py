"""
Simple test script to verify Neo4j connection.
Run this after starting the Docker container to ensure everything works.
"""
import logging
from db_manager import get_db_manager

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)

def main():
    """Test Neo4j connection."""
    print("Testing Neo4j connection...")
    
    try:
        db = get_db_manager()
        db.verify_connectivity()
        print("✅ Connection successful!")
        
        # Test a simple query
        with db.get_session() as session:
            result = session.run("RETURN 'Hello from Neo4j!' as message")
            record = result.single()
            print(f"✅ Query test: {record['message']}")
            
    except Exception as e:
        print(f"❌ Connection failed: {e}")
        print("\nMake sure:")
        print("1. Docker container is running: docker-compose up -d")
        print("2. Neo4j is accessible at the URI in your .env file")
        print("3. Credentials in .env match docker-compose.yml")
        return 1
    
    return 0

if __name__ == "__main__":
    exit(main())
