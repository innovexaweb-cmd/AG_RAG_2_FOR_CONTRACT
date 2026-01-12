"""
Neo4j database connection manager using singleton pattern.
"""
from neo4j import GraphDatabase
from typing import Optional
import logging
from config import settings

logger = logging.getLogger(__name__)


class Neo4jManager:
    """
    Singleton class for managing Neo4j database connections.
    Ensures only one connection pool is created and reused.
    """
    _instance: Optional['Neo4jManager'] = None
    _driver: Optional[GraphDatabase.driver] = None
    _initialized: bool = False

    def __new__(cls):
        """Ensure only one instance exists (singleton pattern)."""
        if cls._instance is None:
            cls._instance = super(Neo4jManager, cls).__new__(cls)
        return cls._instance

    def __init__(self):
        """Initialize the connection if not already done."""
        if not self._initialized:
            self._initialize()

    def _initialize(self):
        """Initialize the Neo4j driver connection."""
        if self._driver is None:
            try:
                self._driver = GraphDatabase.driver(
                    settings.NEO4J_URI,
                    auth=(settings.NEO4J_USER, settings.NEO4J_PASSWORD)
                )
                # Verify connectivity
                self.verify_connectivity()
                self._initialized = True
                logger.info(f"Successfully connected to Neo4j at {settings.NEO4J_URI}")
            except Exception as e:
                logger.error(f"Failed to initialize Neo4j connection: {e}")
                raise

    def verify_connectivity(self) -> bool:
        """
        Verify that the database connection is working.
        
        Returns:
            bool: True if connection is successful, raises exception otherwise
        """
        try:
            with self._driver.session(database=settings.NEO4J_DATABASE) as session:
                result = session.run("RETURN 1 as test")
                result.single()
                logger.info("Neo4j connectivity verified successfully")
                return True
        except Exception as e:
            logger.error(f"Neo4j connectivity check failed: {e}")
            raise ConnectionError(f"Cannot connect to Neo4j: {e}")

    def get_driver(self):
        """
        Get the Neo4j driver instance.
        
        Returns:
            GraphDatabase.driver: The Neo4j driver
        """
        if self._driver is None:
            self._initialize()
        return self._driver

    def get_session(self, database: Optional[str] = None):
        """
        Get a new Neo4j session.
        
        Args:
            database: Optional database name, defaults to settings.NEO4J_DATABASE
            
        Returns:
            Session: A Neo4j session
        """
        if self._driver is None:
            self._initialize()
        db = database or settings.NEO4J_DATABASE
        return self._driver.session(database=db)

    def close(self):
        """Close the Neo4j driver connection."""
        if self._driver is not None:
            self._driver.close()
            self._driver = None
            self._initialized = False
            logger.info("Neo4j connection closed")

    def __enter__(self):
        """Context manager entry."""
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        """Context manager exit."""
        self.close()


# Convenience function to get the singleton instance
def get_db_manager() -> Neo4jManager:
    """
    Get the singleton Neo4jManager instance.
    
    Returns:
        Neo4jManager: The singleton instance
    """
    return Neo4jManager()
