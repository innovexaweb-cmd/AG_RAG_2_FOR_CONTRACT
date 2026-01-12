# Legal Detective - Agentic GraphRAG for Legal Contract Review

A hybrid retrieval system (Vector + Graph) with agentic orchestration for answering complex multi-hop reasoning questions in legal contract datasets.

## Project Structure

```
.
├── docker-compose.yml      # Neo4j container configuration
├── config.py              # Configuration management (pydantic-settings)
├── db_manager.py          # Neo4j connection manager (singleton)
├── schema.py              # Legal ontology schema (Pydantic models)
├── extraction.py          # Entity extraction service (LangChain structured output)
├── ingest.py              # Ingestion pipeline (PDF → Neo4j)
├── agent.py               # Agentic workflow (LangGraph)
├── requirements.txt       # Python dependencies
├── test_connection.py     # Database connection test
├── test_extraction.py     # Entity extraction test
├── test_ingestion.py      # Ingestion pipeline test
├── test_agent.py          # Agent workflow test
├── data/                  # Directory for PDF contract files
├── .env.example          # Environment variables template
└── README.md             # This file
```

## Prerequisites

- Python 3.11+
- Docker and Docker Compose
- OpenAI API key (or alternative LLM provider)

## Quick Start

1. **Clone and navigate to the project directory**

2. **Set up environment variables**
   ```bash
   cp .env.example .env
   # Edit .env and add your OPENAI_API_KEY
   ```

3. **Start Neo4j container**
   ```bash
   docker-compose up -d
   ```

4. **Verify Neo4j is running**
   - Browser UI: http://localhost:7474
   - Default credentials: neo4j / legal123

5. **Install Python dependencies**
   ```bash
   pip install -r requirements.txt
   ```

6. **Test database connection**
   ```bash
   python test_connection.py
   ```

7. **Test entity extraction** (requires OPENAI_API_KEY)
   ```bash
   python test_extraction.py
   ```

8. **Ingest a PDF contract** (requires OPENAI_API_KEY and a PDF in /data)
   ```bash
   python test_ingestion.py
   ```
   
   Or programmatically:
   ```python
   from ingest import ingest_pdf
   ingest_pdf("data/contract.pdf", contract_id="contract_001")
   ```

10. **Run the Full Application (Web UI)**
    ```bash
    python run_app.py
    ```
    - Backend: http://localhost:8000
    - Frontend: http://localhost:5173

## UI Components (React)

The React frontend provides a professional "Legal Tech" dashboard:
- **Intelligence Dashboard**: Real-time stats from Neo4j (Contracts, Parties, Clauses)
- **Agentic Chat**: Multi-hop reasoning interface with thought-trace visibility
- **Smart Ingestion**: Drag-and-drop PDF upload with background graph construction
- **Hybrid Visualization**: Insight into which retrieval method (Graph or Vector) was used for each answer

## API Endpoints (FastAPI)

- `POST /query`: Run agentic search
- `POST /upload`: Ingest new PDF contracts
- `GET /stats`: Get database metrics


## Architecture Overview

The system consists of three main pipelines:

1. **Knowledge Cartographer** (Ingestion) - Converts PDFs to Knowledge Graph
2. **Graph Indexer** (GraphRAG) - Creates community summaries
3. **Investigator Agent** (LangGraph) - Agentic retrieval workflow

## Components

### 1. Schema (`schema.py`)
Defines the legal ontology using Pydantic models:
- **Contract**: title, effective_date, expiration_date, jurisdiction
- **Party**: name, role (with enum for common roles)
- **Clause**: type, text_snippet, risk_level (with focus on Termination clauses for CUAD)

### 2. Entity Extraction (`extraction.py`)
LLM-driven extraction service using LangChain's `with_structured_output`:
- Extracts Contract, Party, and Clause entities from raw text
- Special focus on Termination clauses (CUAD dataset requirement)
- Supports batch processing
- Uses OpenAI GPT-4o by default (configurable)

### 3. Ingestion Pipeline (`ingest.py`)
Complete pipeline for converting PDF contracts into Neo4j knowledge graph:
- **PDF Reading**: Extracts text from PDF files using pypdf
- **Text Chunking**: Splits text into chunks with overlap (configurable size)
- **Entity Extraction**: Uses extraction service to extract entities from chunks
- **Entity Resolution**: Merges extractions and deduplicates parties by normalized name
- **Graph Ingestion**: Writes to Neo4j using Cypher MERGE statements
  - Ensures Party nodes are unique by name (normalized)
  - Creates Contract, Party, Clause nodes
  - Establishes relationships: PARTY_TO, HAS_CLAUSE, GOVERNED_BY, MENTIONS

### 4. Vector Store (`vector_store.py`)
FAISS-based vector store for semantic search on clause text chunks:
- Indexes clause text snippets with metadata (clause_id, type, risk_level, contract_id)
- Provides semantic search using OpenAI embeddings
- Persists to disk for reuse across sessions
- Supports filtering by metadata

### 5. Agentic Workflow (`agent.py`) - **HYBRID RETRIEVAL**
LangGraph-based agent with hybrid retrieval (Graph + Vector):
- **AgentState**: TypedDict with messages, current_step, retrieved_docs, vector_results, use_vector_fallback
- **router Node**: Analyzes query and decides initial retrieval strategy (graph or vector)
- **generate_cypher Node**: Converts natural language questions to Cypher queries
  - Includes complete graph schema in prompt to prevent hallucination
  - Handles multi-hop reasoning questions
- **execute_cypher Node**: Executes Cypher queries against Neo4j
  - Formats results for answer generation
  - **Fallback**: If query fails or returns no results, falls back to vector search
- **vector_search Node**: Performs semantic search on clause text chunks
  - Used as fallback when Cypher fails or returns empty
  - Also used for semantic/text-based queries
- **generate_answer Node**: Synthesizes natural language answers from query results
  - Handles both graph and vector results
  - Adapts prompts based on result source
- **Workflow**: 
  ```
  Start → Router → [Generate Cypher → Execute Cypher] OR [Vector Search] 
         → (Fallback to Vector if Cypher fails) → Generate Answer → End
  ```

### Usage Examples

**Entity Extraction:**
```python
from extraction import EntityExtractor

extractor = EntityExtractor()
result = extractor.extract(contract_text)

# Access extracted entities
print(f"Parties: {result.parties}")
print(f"Termination clauses: {[c for c in result.clauses if c.type.value == 'Termination']}")
```

**Ingestion:**
```python
from ingest import IngestionPipeline, ingest_pdf

# Ingest a single PDF
ingest_pdf("data/contract.pdf", contract_id="contract_001")

# Or ingest entire directory
pipeline = IngestionPipeline()
pipeline.ingest_directory("data")
```

**Agentic Querying (Hybrid Retrieval):**
```python
from agent import LegalContractAgent, query_contracts

# Simple query (automatically uses Graph or Vector as needed)
answer = query_contracts("Which contracts involve Acme Corporation?")

# Aggregation query (uses Graph)
answer = query_contracts("How many contracts are governed by New York?")

# Multi-hop query (uses Graph)
answer = query_contracts("What is the termination notice period for contracts signed by Vendor X?")

# Semantic query (uses Vector or falls back from Graph)
answer = query_contracts("What are the payment terms mentioned in the contracts?")

# Stream execution for real-time updates
agent = LegalContractAgent()
for state in agent.stream_query("Find contracts with termination clauses"):
    print(state)
```

## Evaluation Queries

The system is designed to handle three types of queries that standard RAG cannot answer:

1. **Aggregation**: "How many contracts are governed by the state of New York?"
   - GraphRAG counts relationships accurately
   - Vector RAG limitation: Cannot count accurately

2. **Multi-hop**: "What is the termination notice period for the contract signed by 'Service Provider X'?"
   - GraphRAG traverses: Party → Contract → Clause
   - Vector RAG limitation: Cannot follow relationships

3. **Conflict Detection**: "Do we have any contracts with 'Vendor Y' that conflict with our standard 30-day payment term?"
   - GraphRAG compares specific clause properties
   - Vector RAG limitation: Cannot compare structured properties

Run the evaluation suite:
```bash
python test_hybrid.py
```

## Next Steps

The following components are still to be implemented:
- Graph Indexer (Community Detection & Summarization using Leiden Algorithm)
- Grader node for self-correction and query rewriting
