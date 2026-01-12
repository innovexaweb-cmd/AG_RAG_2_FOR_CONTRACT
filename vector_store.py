"""
Vector store management for clause text chunks using FAISS.
Provides semantic search capabilities for hybrid retrieval.
"""
import logging
import pickle
from pathlib import Path
from typing import List, Dict, Optional, Tuple
from langchain_openai import OpenAIEmbeddings
from langchain_community.vectorstores import FAISS
from langchain_core.documents import Document
from config import settings

logger = logging.getLogger(__name__)


class ClauseVectorStore:
    """
    Manages vector store for clause text chunks using FAISS.
    """
    
    def __init__(self, persist_directory: Optional[str] = None):
        """
        Initialize the vector store.
        
        Args:
            persist_directory: Optional directory to persist the vector store
        """
        if not settings.OPENAI_API_KEY:
            raise ValueError("OPENAI_API_KEY must be set for embeddings")
        
        self.embeddings = OpenAIEmbeddings(
            model=settings.EMBEDDING_MODEL,
            api_key=settings.OPENAI_API_KEY
        )
        self.persist_directory = persist_directory or "vector_store"
        self.vectorstore: Optional[FAISS] = None
        self._load_or_create()
        
        logger.info("ClauseVectorStore initialized")
    
    def _load_or_create(self):
        """Load existing vector store or create a new one."""
        persist_path = Path(self.persist_directory)
        
        if persist_path.exists() and (persist_path / "index.faiss").exists():
            try:
                logger.info(f"Loading vector store from {persist_path}")
                self.vectorstore = FAISS.load_local(
                    str(persist_path),
                    self.embeddings,
                    allow_dangerous_deserialization=True
                )
                logger.info("Vector store loaded successfully")
            except Exception as e:
                logger.warning(f"Failed to load vector store: {e}. Creating new one.")
                self.vectorstore = FAISS.from_texts([], self.embeddings)
        else:
            logger.info("Creating new vector store")
            # FAISS requires at least one text to determine embedding dimensions
            # Create with a dummy text, will be replaced when real data is added
            dummy_text = "dummy"
            self.vectorstore = FAISS.from_texts([dummy_text], self.embeddings)
            # Remove the dummy text by creating a new store when we add real data
            self._has_dummy = True
    
    def add_clauses(
        self, 
        clauses: List[Dict], 
        contract_id: Optional[str] = None
    ) -> int:
        """
        Add clause text chunks to the vector store.
        
        Args:
            clauses: List of clause dictionaries with 'text_snippet', 'type', 'id', etc.
            contract_id: Optional contract ID for metadata
            
        Returns:
            Number of clauses added
        """
        if not clauses:
            return 0
        
        documents = []
        for clause in clauses:
            # Create document with clause text and metadata
            text = clause.get('text_snippet', '')
            if not text:
                continue
            
            metadata = {
                'clause_id': clause.get('id', ''),
                'clause_type': clause.get('type', ''),
                'risk_level': clause.get('risk_level', ''),
                'contract_id': contract_id or clause.get('contract_id', ''),
            }
            
            doc = Document(page_content=text, metadata=metadata)
            documents.append(doc)
        
        if documents:
            # Add to existing vectorstore or create new one
            if self.vectorstore is None:
                self.vectorstore = FAISS.from_documents(documents, self.embeddings)
            else:
                # If we have a dummy text, recreate the store with real data
                if hasattr(self, '_has_dummy') and self._has_dummy:
                    # Recreate with real documents
                    self.vectorstore = FAISS.from_documents(documents, self.embeddings)
                    self._has_dummy = False
                else:
                    # Add documents to existing store
                    self.vectorstore.add_documents(documents)
            
            logger.info(f"Added {len(documents)} clauses to vector store")
            return len(documents)
        
        return 0
    
    def search(
        self, 
        query: str, 
        k: int = 5,
        filter_dict: Optional[Dict] = None
    ) -> List[Document]:
        """
        Search for similar clause text chunks.
        
        Args:
            query: Search query text
            k: Number of results to return
            filter_dict: Optional metadata filters
            
        Returns:
            List of relevant Document objects
        """
        if self.vectorstore is None:
            logger.warning("Vector store is empty")
            return []
        
        try:
            if filter_dict:
                # FAISS doesn't support filtering directly, so we'll search and filter results
                results = self.vectorstore.similarity_search(query, k=k * 2)  # Get more to filter
                # Filter by metadata
                filtered = [
                    doc for doc in results
                    if all(doc.metadata.get(k) == v for k, v in filter_dict.items())
                ]
                return filtered[:k]
            else:
                return self.vectorstore.similarity_search(query, k=k)
        except Exception as e:
            logger.error(f"Vector search failed: {e}")
            return []
    
    def search_with_scores(
        self, 
        query: str, 
        k: int = 5
    ) -> List[Tuple[Document, float]]:
        """
        Search with similarity scores.
        
        Args:
            query: Search query text
            k: Number of results to return
            
        Returns:
            List of (Document, score) tuples
        """
        if self.vectorstore is None:
            return []
        
        try:
            return self.vectorstore.similarity_search_with_score(query, k=k)
        except Exception as e:
            logger.error(f"Vector search with scores failed: {e}")
            return []
    
    def persist(self):
        """Persist the vector store to disk."""
        if self.vectorstore is None:
            logger.warning("No vector store to persist")
            return
        
        persist_path = Path(self.persist_directory)
        persist_path.mkdir(parents=True, exist_ok=True)
        
        try:
            self.vectorstore.save_local(str(persist_path))
            logger.info(f"Vector store persisted to {persist_path}")
        except Exception as e:
            logger.error(f"Failed to persist vector store: {e}")
    
    def get_stats(self) -> Dict:
        """
        Get statistics about the vector store.
        
        Returns:
            Dictionary with stats
        """
        if self.vectorstore is None:
            return {"total_clauses": 0}
        
        # FAISS doesn't expose a direct count, so we'll estimate
        # by trying to get all documents (not efficient, but for stats)
        try:
            # This is a workaround - FAISS doesn't have a direct count method
            # We'll return metadata about the store
            return {
                "total_clauses": "Unknown (FAISS doesn't expose count)",
                "embedding_model": settings.EMBEDDING_MODEL,
                "persist_directory": self.persist_directory
            }
        except Exception as e:
            logger.error(f"Failed to get stats: {e}")
            return {"error": str(e)}


# Global vector store instance
_vector_store_instance: Optional[ClauseVectorStore] = None


def get_vector_store(persist_directory: Optional[str] = None) -> ClauseVectorStore:
    """
    Get or create the global vector store instance.
    
    Args:
        persist_directory: Optional directory to persist the vector store
        
    Returns:
        ClauseVectorStore instance
    """
    global _vector_store_instance
    
    if _vector_store_instance is None:
        _vector_store_instance = ClauseVectorStore(persist_directory=persist_directory)
    
    return _vector_store_instance
