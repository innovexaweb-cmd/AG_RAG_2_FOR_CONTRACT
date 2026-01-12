"""
Configuration management using pydantic-settings for environment variables.
"""
from pydantic_settings import BaseSettings, SettingsConfigDict
from typing import Optional


class Settings(BaseSettings):
    """Application settings loaded from environment variables."""
    
    # Neo4j Configuration
    NEO4J_URI: str = "bolt://localhost:7687"
    NEO4J_USER: str = "neo4j"
    NEO4J_PASSWORD: str = "legal123"
    NEO4J_DATABASE: str = "neo4j"
    
    # OpenAI Configuration
    OPENAI_API_KEY: Optional[str] = None
    
    # LLM Configuration
    LLM_MODEL: str = "gpt-4o"
    LLM_TEMPERATURE: float = 0.0
    
    # Embedding Configuration
    EMBEDDING_MODEL: str = "text-embedding-3-small"
    EMBEDDING_DIMENSIONS: int = 1536
    
    # Alternative LLM Configuration (for Groq/Ollama)
    USE_ALTERNATIVE_LLM: bool = False
    GROQ_API_KEY: Optional[str] = None
    GROQ_MODEL: str = "llama-3-70b-8192"
    OLLAMA_BASE_URL: Optional[str] = None
    OLLAMA_MODEL: str = "llama3:70b"
    
    # Processing Configuration
    CHUNK_SIZE: int = 2000
    CHUNK_OVERLAP: int = 200
    
    # Vector Store Configuration
    VECTOR_INDEX_NAME: str = "contract_embeddings"
    
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=True,
        extra="ignore"
    )


# Global settings instance
settings = Settings()
