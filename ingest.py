"""
Ingestion pipeline for converting PDF contracts into Neo4j knowledge graph.
Handles PDF reading, text chunking, entity extraction, and graph ingestion.
"""
import logging
import os
from pathlib import Path
from typing import List, Optional, Dict, Set
from pypdf import PdfReader
import pdfplumber
import fitz  # PyMuPDF
from langchain_text_splitters import RecursiveCharacterTextSplitter
from extraction import EntityExtractor
from schema import ContractExtraction, Contract, Party, Clause
from db_manager import get_db_manager
from vector_store import get_vector_store
from config import settings

logger = logging.getLogger(__name__)


class IngestionPipeline:
    """
    Pipeline for ingesting contract PDFs into Neo4j knowledge graph.
    """
    
    def __init__(self):
        """Initialize the ingestion pipeline."""
        self.extractor = EntityExtractor()
        self.db = get_db_manager()
        self.vector_store = get_vector_store()
        self.text_splitter = RecursiveCharacterTextSplitter(
            chunk_size=settings.CHUNK_SIZE,
            chunk_overlap=settings.CHUNK_OVERLAP,
            length_function=len,
            separators=["\n\n", "\n", ". ", " ", ""]
        )
        logger.info("IngestionPipeline initialized")
    
    def read_pdf(self, pdf_path: str) -> str:
        """
        Read text from a PDF file using multiple extraction methods for better accuracy.
        Tries PyMuPDF first (best for complex PDFs), then pdfplumber, then pypdf as fallback.
        
        Args:
            pdf_path: Path to the PDF file
            
        Returns:
            Extracted text from the PDF
        """
        try:
            logger.info(f"Reading PDF: {pdf_path}")
            text_parts = []
            
            # Method 1: Try PyMuPDF (best for complex PDFs, preserves layout)
            try:
                doc = fitz.open(pdf_path)
                for page_num, page in enumerate(doc, 1):
                    text = page.get_text("text")  # "text" mode preserves better formatting
                    if text.strip():
                        text_parts.append(text)
                        logger.debug(f"PyMuPDF: Extracted {len(text)} chars from page {page_num}")
                doc.close()
                if text_parts:
                    full_text = "\n\n".join(text_parts)
                    logger.info(f"PyMuPDF extracted {len(full_text)} total characters")
                    return full_text
            except Exception as e:
                logger.warning(f"PyMuPDF extraction failed: {e}, trying pdfplumber...")
            
            # Method 2: Try pdfplumber (good for tables and structured content)
            try:
                text_parts = []
                with pdfplumber.open(pdf_path) as pdf:
                    for page_num, page in enumerate(pdf.pages, 1):
                        text = page.extract_text()
                        if text and text.strip():
                            text_parts.append(text)
                            logger.debug(f"pdfplumber: Extracted {len(text)} chars from page {page_num}")
                if text_parts:
                    full_text = "\n\n".join(text_parts)
                    logger.info(f"pdfplumber extracted {len(full_text)} total characters")
                    return full_text
            except Exception as e:
                logger.warning(f"pdfplumber extraction failed: {e}, trying pypdf...")
            
            # Method 3: Fallback to pypdf
            text_parts = []
            reader = PdfReader(pdf_path)
            for page_num, page in enumerate(reader.pages, 1):
                text = page.extract_text()
                if text.strip():
                    text_parts.append(text)
                    logger.debug(f"pypdf: Extracted {len(text)} chars from page {page_num}")
            
            if not text_parts:
                raise ValueError("No text could be extracted from PDF using any method")
            
            full_text = "\n\n".join(text_parts)
            logger.info(f"pypdf extracted {len(full_text)} total characters")
            return full_text
            
        except Exception as e:
            logger.error(f"Failed to read PDF {pdf_path}: {e}", exc_info=True)
            raise
    
    def chunk_text(self, text: str) -> List[str]:
        """
        Split text into chunks with overlap.
        
        Args:
            text: Full text to chunk
            
        Returns:
            List of text chunks
        """
        chunks = self.text_splitter.split_text(text)
        logger.info(f"Split text into {len(chunks)} chunks")
        return chunks
    
    def extract_entities_from_chunks(self, chunks: List[str]) -> List[ContractExtraction]:
        """
        Extract entities from all text chunks.
        
        Args:
            chunks: List of text chunks
            
        Returns:
            List of ContractExtraction objects
        """
        logger.info(f"Extracting entities from {len(chunks)} chunks...")
        extractions = self.extractor.extract_batch(chunks)
        
        total_parties = sum(len(e.parties) for e in extractions)
        total_clauses = sum(len(e.clauses) for e in extractions)
        logger.info(f"Extracted {total_parties} parties and {total_clauses} clauses across all chunks")
        
        return extractions
    
    def normalize_party_name(self, name: str) -> str:
        """
        Normalize party name for entity resolution.
        Removes common suffixes and normalizes whitespace.
        
        Args:
            name: Party name to normalize
            
        Returns:
            Normalized party name
        """
        # Remove common legal suffixes and normalize
        name = name.strip()
        suffixes = ["Inc.", "Inc", "LLC", "L.L.C.", "Corp.", "Corporation", 
                   "Ltd.", "Limited", "LP", "LLP", "PC", "P.C."]
        
        for suffix in suffixes:
            if name.endswith(f" {suffix}") or name.endswith(f", {suffix}"):
                name = name.rsplit(suffix, 1)[0].strip().rstrip(',').strip()
        
        # Normalize whitespace
        name = " ".join(name.split())
        return name
    
    def merge_extractions(self, extractions: List[ContractExtraction]) -> ContractExtraction:
        """
        Merge multiple extractions from different chunks into a single extraction.
        Handles entity resolution for parties (deduplication by normalized name).
        
        Args:
            extractions: List of extractions to merge
            
        Returns:
            Merged ContractExtraction
        """
        # Collect contract info (take first non-null value)
        merged_contract = None
        for ext in extractions:
            if ext.contract and not merged_contract:
                merged_contract = ext.contract
                break
        
        # Merge parties with entity resolution
        party_map: Dict[str, Party] = {}  # normalized_name -> Party
        for ext in extractions:
            for party in ext.parties:
                normalized_name = self.normalize_party_name(party.name)
                # Use first occurrence or merge roles if needed
                if normalized_name not in party_map:
                    party_map[normalized_name] = party
                # If same party with different role, keep the more specific one
                elif party.role.value != "Other" and party_map[normalized_name].role.value == "Other":
                    party_map[normalized_name] = party
        
        # Collect all clauses
        all_clauses: List[Clause] = []
        seen_clauses: Set[str] = set()  # Use text_snippet hash to avoid duplicates
        for ext in extractions:
            for clause in ext.clauses:
                clause_key = f"{clause.type.value}:{clause.text_snippet[:100]}"
                if clause_key not in seen_clauses:
                    all_clauses.append(clause)
                    seen_clauses.add(clause_key)
        
        return ContractExtraction(
            contract=merged_contract,
            parties=list(party_map.values()),
            clauses=all_clauses
        )
    
    def create_contract_node(self, session, contract: Contract, contract_id: str) -> str:
        """
        Create or merge a Contract node in Neo4j.
        
        Args:
            session: Neo4j session
            contract: Contract object
            contract_id: Unique identifier for the contract
            
        Returns:
            Contract node ID
        """
        query = """
        MERGE (c:Contract {id: $contract_id})
        SET c.title = COALESCE($title, c.title),
            c.effective_date = COALESCE($effective_date, c.effective_date),
            c.expiration_date = COALESCE($expiration_date, c.expiration_date),
            c.jurisdiction = COALESCE($jurisdiction, c.jurisdiction)
        RETURN id(c) as node_id
        """
        
        result = session.run(
            query,
            contract_id=contract_id,
            title=contract.title if contract else None,
            effective_date=contract.effective_date if contract else None,
            expiration_date=contract.expiration_date if contract else None,
            jurisdiction=contract.jurisdiction if contract else None
        )
        record = result.single()
        return record["node_id"]
    
    def create_party_node(self, session, party: Party) -> int:
        """
        Create or merge a Party node in Neo4j.
        Ensures uniqueness by name (normalized).
        
        Args:
            session: Neo4j session
            party: Party object
            
        Returns:
            Party node ID
        """
        normalized_name = self.normalize_party_name(party.name)
        
        query = """
        MERGE (p:Party {name: $normalized_name})
        SET p.original_name = $original_name,
            p.role = $role
        RETURN id(p) as node_id
        """
        
        result = session.run(
            query,
            normalized_name=normalized_name,
            original_name=party.name,
            role=party.role.value
        )
        record = result.single()
        return record["node_id"]
    
    def create_clause_node(self, session, clause: Clause, contract_id: str) -> int:
        """
        Create a Clause node in Neo4j and link it to Contract.
        
        Args:
            session: Neo4j session
            clause: Clause object
            contract_id: Contract identifier
            
        Returns:
            Clause node ID
        """
        # Create clause with unique identifier based on text snippet hash
        # Use abs() to ensure positive hash value
        text_hash = abs(hash(clause.text_snippet[:100]))
        clause_id = f"{contract_id}_{clause.type.value}_{text_hash}"
        
        query = """
        MERGE (cl:Clause {id: $clause_id})
        SET cl.type = $type,
            cl.text_snippet = $text_snippet,
            cl.risk_level = $risk_level
        WITH cl
        MATCH (c:Contract {id: $contract_id})
        MERGE (c)-[:HAS_CLAUSE]->(cl)
        RETURN id(cl) as node_id
        """
        
        result = session.run(
            query,
            clause_id=clause_id,
            type=clause.type.value,
            text_snippet=clause.text_snippet,
            risk_level=clause.risk_level.value,
            contract_id=contract_id
        )
        record = result.single()
        return record["node_id"]
    
    def create_relationships(self, session, extraction: ContractExtraction, contract_id: str):
        """
        Create relationships between entities.
        
        Args:
            session: Neo4j session
            extraction: Merged extraction
            contract_id: Contract identifier
        """
        # Create Party -> Contract relationships
        for party in extraction.parties:
            normalized_name = self.normalize_party_name(party.name)
            
            query = """
            MATCH (p:Party {name: $normalized_name})
            MATCH (c:Contract {id: $contract_id})
            MERGE (p)-[:PARTY_TO]->(c)
            """
            session.run(query, normalized_name=normalized_name, contract_id=contract_id)
        
        # Create Contract -> Jurisdiction relationship (if jurisdiction exists)
        if extraction.contract and extraction.contract.jurisdiction:
            query = """
            MATCH (c:Contract {id: $contract_id})
            MERGE (j:Jurisdiction {name: $jurisdiction})
            MERGE (c)-[:GOVERNED_BY]->(j)
            """
            session.run(query, contract_id=contract_id, jurisdiction=extraction.contract.jurisdiction)
        
        # Create Clause -> Party relationships (if clause mentions parties)
        # This is a simplified version - could be enhanced with NLP
        for clause in extraction.clauses:
            text_hash = abs(hash(clause.text_snippet[:100]))
            clause_id = f"{contract_id}_{clause.type.value}_{text_hash}"
            for party in extraction.parties:
                normalized_name = self.normalize_party_name(party.name)
                # Check if party name appears in clause text
                if normalized_name.lower() in clause.text_snippet.lower():
                    query = """
                    MATCH (cl:Clause {id: $clause_id})
                    MATCH (p:Party {name: $normalized_name})
                    MERGE (cl)-[:MENTIONS]->(p)
                    """
                    session.run(query, clause_id=clause_id, normalized_name=normalized_name)
    
    def ingest_pdf(self, pdf_path: str, contract_id: Optional[str] = None) -> str:
        """
        Ingest a single PDF file into Neo4j.
        
        Args:
            pdf_path: Path to the PDF file
            contract_id: Optional contract identifier (defaults to filename)
            
        Returns:
            Contract ID used in Neo4j
        """
        if contract_id is None:
            contract_id = Path(pdf_path).stem
        
        logger.info(f"Starting ingestion of {pdf_path} as contract {contract_id}")
        
        try:
            # Step 1: Read PDF
            text = self.read_pdf(pdf_path)
            
            # Step 2: Chunk text
            chunks = self.chunk_text(text)
            
            # Step 3: Extract entities from chunks
            extractions = self.extract_entities_from_chunks(chunks)
            
            # Step 4: Merge extractions
            merged_extraction = self.merge_extractions(extractions)
            
            # Step 5: Write to Neo4j
            with self.db.get_session() as session:
                # Create contract node
                contract_node_id = self.create_contract_node(
                    session, 
                    merged_extraction.contract, 
                    contract_id
                )
                
                # Create party nodes (unique by normalized name)
                party_ids = []
                for party in merged_extraction.parties:
                    party_id = self.create_party_node(session, party)
                    party_ids.append(party_id)
                
                # Create clause nodes
                clause_ids = []
                for clause in merged_extraction.clauses:
                    clause_id = self.create_clause_node(session, clause, contract_id)
                    clause_ids.append(clause_id)
                
                # Create relationships
                self.create_relationships(session, merged_extraction, contract_id)
            
            # Step 6: Index clauses in vector store
            clause_dicts = []
            for clause in merged_extraction.clauses:
                text_hash = abs(hash(clause.text_snippet[:100]))
                clause_id = f"{contract_id}_{clause.type.value}_{text_hash}"
                clause_dicts.append({
                    'id': clause_id,
                    'text_snippet': clause.text_snippet,
                    'type': clause.type.value,
                    'risk_level': clause.risk_level.value,
                    'contract_id': contract_id
                })
            
            if clause_dicts:
                self.vector_store.add_clauses(clause_dicts, contract_id=contract_id)
                self.vector_store.persist()
                logger.info(f"Indexed {len(clause_dicts)} clauses in vector store")
            
            logger.info(f"Successfully ingested {pdf_path}")
            logger.info(f"  - Contract: {contract_id}")
            logger.info(f"  - Parties: {len(party_ids)}")
            logger.info(f"  - Clauses: {len(clause_ids)}")
            
            return contract_id
            
        except Exception as e:
            logger.error(f"Failed to ingest {pdf_path}: {e}", exc_info=True)
            raise
    
    def ingest_directory(self, data_dir: str = "data") -> List[str]:
        """
        Ingest all PDF files from a directory.
        
        Args:
            data_dir: Directory containing PDF files
            
        Returns:
            List of contract IDs that were ingested
        """
        data_path = Path(data_dir)
        if not data_path.exists():
            logger.warning(f"Data directory {data_dir} does not exist")
            return []
        
        pdf_files = list(data_path.glob("*.pdf"))
        if not pdf_files:
            logger.warning(f"No PDF files found in {data_dir}")
            return []
        
        logger.info(f"Found {len(pdf_files)} PDF files to ingest")
        
        contract_ids = []
        for pdf_file in pdf_files:
            try:
                contract_id = self.ingest_pdf(str(pdf_file))
                contract_ids.append(contract_id)
            except Exception as e:
                logger.error(f"Failed to ingest {pdf_file}: {e}")
                continue
        
        logger.info(f"Successfully ingested {len(contract_ids)}/{len(pdf_files)} contracts")
        return contract_ids


# Convenience function
def ingest_pdf(pdf_path: str, contract_id: Optional[str] = None) -> str:
    """
    Convenience function to ingest a single PDF.
    
    Args:
        pdf_path: Path to PDF file
        contract_id: Optional contract identifier
        
    Returns:
        Contract ID
    """
    pipeline = IngestionPipeline()
    return pipeline.ingest_pdf(pdf_path, contract_id)
