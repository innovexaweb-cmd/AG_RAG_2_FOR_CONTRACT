# Setup Guide

## Initial Setup

1. **Create environment file**
   ```bash
   # Copy the example and edit with your values
   # Note: .env.example is provided as a template
   # Create .env manually with your configuration
   ```

2. **Start Neo4j with Docker**
   ```bash
   docker-compose up -d
   ```

3. **Verify Neo4j is running**
   - Check logs: `docker-compose logs neo4j`
   - Access browser UI: http://localhost:7474
   - Login with: neo4j / legal123

4. **Install Python dependencies**
   ```bash
   pip install -r requirements.txt
   ```

5. **Test connection**
   ```bash
   python test_connection.py
   ```

## Neo4j Plugins (APOC & GDS)

The docker-compose.yml attempts to auto-enable APOC and Graph Data Science plugins. If they're not available after startup:

### Option 1: Use Neo4j Desktop
- Download Neo4j Desktop
- Create a new database
- Install APOC and GDS plugins via the interface

### Option 2: Manual Plugin Installation (Docker)
1. Download plugin JARs:
   - APOC: https://github.com/neo4j/apoc/releases
   - GDS: https://neo4j.com/labs/graph-data-science/

2. Copy to plugin directory:
   ```bash
   docker cp apoc-*.jar legal-detective-neo4j:/var/lib/neo4j/plugins/
   docker cp neo4j-graph-data-science-*.jar legal-detective-neo4j:/var/lib/neo4j/plugins/
   docker-compose restart neo4j
   ```

### Option 3: Use Neo4j AuraDB (Cloud)
- Sign up at https://neo4j.com/cloud/aura/
- Create a free tier database
- Update NEO4J_URI in .env to your AuraDB connection string

## Environment Variables

Required variables in `.env`:
- `NEO4J_URI`: Neo4j connection URI
- `NEO4J_USER`: Database username
- `NEO4J_PASSWORD`: Database password
- `OPENAI_API_KEY`: Your OpenAI API key (or configure alternative LLM)

Optional variables:
- `LLM_MODEL`: Model to use (default: gpt-4o)
- `EMBEDDING_MODEL`: Embedding model (default: text-embedding-3-small)
- `CHUNK_SIZE`: Text chunk size for processing (default: 2000)
- `CHUNK_OVERLAP`: Overlap between chunks (default: 200)
