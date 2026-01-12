"""
Entity extraction service using LangChain's structured output.
Extracts Contract, Party, and Clause entities from raw text with focus on CUAD dataset requirements.
"""
import logging
from typing import Optional, List
from langchain_openai import ChatOpenAI
from langchain_core.prompts import ChatPromptTemplate
from langchain_core.output_parsers import PydanticOutputParser
from schema import ContractExtraction, Contract, Party, Clause
from config import settings

logger = logging.getLogger(__name__)


class EntityExtractor:
    """
    Service for extracting structured entities from contract text using LLM.
    Uses LangChain's with_structured_output for reliable extraction.
    """
    
    def __init__(self, model_name: Optional[str] = None, temperature: Optional[float] = None):
        """
        Initialize the entity extractor.
        
        Args:
            model_name: LLM model name (defaults to settings.LLM_MODEL)
            temperature: LLM temperature (defaults to settings.LLM_TEMPERATURE)
        """
        self.model_name = model_name or settings.LLM_MODEL
        self.temperature = temperature if temperature is not None else settings.LLM_TEMPERATURE
        
        if not settings.OPENAI_API_KEY:
            raise ValueError("OPENAI_API_KEY must be set in environment variables")
        
        # Initialize the LLM
        self.llm = ChatOpenAI(
            model=self.model_name,
            temperature=self.temperature,
            api_key=settings.OPENAI_API_KEY
        )
        
        # Create structured output chain
        self.extraction_chain = self._create_extraction_chain()
        
        logger.info(f"EntityExtractor initialized with model: {self.model_name}")
    
    def _create_extraction_chain(self):
        """
        Create the extraction chain with structured output.
        
        Returns:
            Chain with structured output bound to ContractExtraction schema
        """
        # System prompt focused on CUAD dataset requirements
        system_prompt = """You are a legal contract analysis expert specializing in extracting structured information from legal documents.

Your task is to extract the following entities from contract text:
1. **Contract Information**: Title, effective date, expiration date, and jurisdiction
2. **Parties**: All parties mentioned with their roles (e.g., Vendor, Client, Licensor, Licensee)
3. **Clauses**: All clauses, with SPECIAL FOCUS on Termination clauses (notice periods, termination conditions, etc.)

For the CUAD dataset, pay particular attention to:
- **Termination clauses**: Extract termination notice periods, conditions, and procedures
- **Parties**: Identify all parties by their full legal names
- **Dates**: Extract effective dates, expiration dates, and any date-related terms
- **Jurisdiction**: Identify governing law and jurisdiction clauses

Extract information accurately and completely. If information is not present in the text, leave fields as null or empty lists.
"""
        
        # User prompt template
        user_prompt = """Extract all relevant entities from the following contract text:

{text}

Return a structured extraction with:
- Contract information (title, dates, jurisdiction) if available
- All parties mentioned with their roles
- All clauses, especially Termination clauses with their text snippets and risk levels
"""
        
        prompt = ChatPromptTemplate.from_messages([
            ("system", system_prompt),
            ("user", user_prompt)
        ])
        
        # Create chain with structured output
        chain = prompt | self.llm.with_structured_output(ContractExtraction)
        
        return chain
    
    def extract(self, text: str) -> ContractExtraction:
        """
        Extract entities from raw text.
        
        Args:
            text: Raw contract text to extract entities from
            
        Returns:
            ContractExtraction object containing extracted entities
            
        Raises:
            Exception: If extraction fails
        """
        if not text or not text.strip():
            logger.warning("Empty text provided for extraction")
            return ContractExtraction()
        
        try:
            logger.debug(f"Extracting entities from text (length: {len(text)} chars)")
            result = self.extraction_chain.invoke({"text": text})
            
            # Log extraction results
            if result.contract:
                logger.info(f"Extracted contract: {result.contract.title or 'Untitled'}")
            logger.info(f"Extracted {len(result.parties)} parties and {len(result.clauses)} clauses")
            
            # Log termination clauses specifically (CUAD focus)
            termination_clauses = [c for c in result.clauses if c.type.value == "Termination"]
            if termination_clauses:
                logger.info(f"Found {len(termination_clauses)} Termination clause(s)")
            
            return result
            
        except Exception as e:
            logger.error(f"Extraction failed: {e}", exc_info=True)
            raise
    
    def extract_batch(self, texts: List[str]) -> List[ContractExtraction]:
        """
        Extract entities from multiple texts in batch.
        
        Args:
            texts: List of raw contract texts
            
        Returns:
            List of ContractExtraction objects
        """
        results = []
        for i, text in enumerate(texts):
            try:
                logger.info(f"Processing text {i+1}/{len(texts)}")
                result = self.extract(text)
                results.append(result)
            except Exception as e:
                logger.error(f"Failed to extract from text {i+1}: {e}")
                # Add empty extraction on failure
                results.append(ContractExtraction())
        
        return results
    
    def extract_termination_clauses(self, text: str) -> List[Clause]:
        """
        Extract only Termination clauses from text (CUAD dataset focus).
        
        Args:
            text: Raw contract text
            
        Returns:
            List of Termination clauses
        """
        extraction = self.extract(text)
        return [clause for clause in extraction.clauses if clause.type.value == "Termination"]


# Convenience function
def extract_entities(text: str, model_name: Optional[str] = None) -> ContractExtraction:
    """
    Convenience function to extract entities from text.
    
    Args:
        text: Raw contract text
        model_name: Optional model name override
        
    Returns:
        ContractExtraction object
    """
    extractor = EntityExtractor(model_name=model_name)
    return extractor.extract(text)
