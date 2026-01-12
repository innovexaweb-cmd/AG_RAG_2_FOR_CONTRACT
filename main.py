from fastapi import FastAPI, UploadFile, File, BackgroundTasks, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel
from typing import List, Optional
import os
import shutil
from pathlib import Path
import uuid
from datetime import datetime

# Import our existing logic
from agent import LegalContractAgent
from ingest import IngestionPipeline
from db_manager import get_db_manager
from vector_store import get_vector_store

app = FastAPI(title="Legal Detective API", version="1.0.0")

# Enable CORS for React frontend
# In production, update this with your actual frontend URLs
ALLOWED_ORIGINS = os.getenv("ALLOWED_ORIGINS", "http://localhost:5173,http://localhost:3000").split(",")

app.add_middleware(
    CORSMiddleware,
    allow_origins=ALLOWED_ORIGINS,  # Update with your Netlify domain in production
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Constants
UPLOAD_DIR = Path("data/uploads")
UPLOAD_DIR.mkdir(parents=True, exist_ok=True)

# State
agent = LegalContractAgent()
pipeline = IngestionPipeline()

class QueryRequest(BaseModel):
    question: str
    contract_ids: Optional[List[str]] = None  # Filter by specific contracts

class QueryResponse(BaseModel):
    answer: str
    steps: List[dict]

@app.get("/")
async def root():
    return {"status": "online", "message": "Legal Detective Agentic GraphRAG API"}

@app.post("/query", response_model=QueryResponse)
async def run_query(request: QueryRequest):
    try:
        # Modify question to include contract filter if specified
        question = request.question
        if request.contract_ids and len(request.contract_ids) > 0:
            contract_filter = ", ".join(request.contract_ids)
            question = f"{question} (Limit analysis to contracts with IDs: {contract_filter})"
        
        steps = []
        # We'll use the stream_query to capture steps for the UI
        final_answer = ""
        for state_update in agent.stream_query(question):
            for node_name, state in state_update.items():
                steps.append({
                    "node": node_name,
                    "step": state.get("current_step", "unknown"),
                    "has_docs": len(state.get("retrieved_docs", [])) > 0 or len(state.get("vector_results", [])) > 0
                })
                # Check for final answer in messages
                ai_msgs = [msg.content for msg in state["messages"] if hasattr(msg, 'content') and not msg.content.startswith("Generated Cypher") and "Query executed" not in msg.content and "Vector search" not in msg.content]
                if ai_msgs:
                    final_answer = ai_msgs[-1]
        
        return QueryResponse(answer=final_answer, steps=steps)
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.post("/upload")
async def upload_document(background_tasks: BackgroundTasks, file: UploadFile = File(...)):
    try:
        if not file.filename:
            raise HTTPException(status_code=400, detail="No filename provided")
        
        if not file.filename.lower().endswith(".pdf"):
            raise HTTPException(status_code=400, detail="Only PDF files are supported")
        
        file_id = str(uuid.uuid4())[:8]
        # Sanitize filename
        safe_filename = file.filename.replace(" ", "_").replace("/", "_").replace("\\", "_")
        file_path = UPLOAD_DIR / f"{file_id}_{safe_filename}"
        
        # Ensure upload directory exists
        UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
        
        # Save file
        with file_path.open("wb") as buffer:
            content = await file.read()
            buffer.write(content)
        
        # Run ingestion in the background
        background_tasks.add_task(pipeline.ingest_pdf, str(file_path), contract_id=file_id)
        
        return {"message": "Upload successful. Ingestion started in background.", "file_id": file_id}
    except HTTPException:
        raise
    except Exception as e:
        import traceback
        traceback.print_exc()
        raise HTTPException(status_code=500, detail=f"Upload failed: {str(e)}")

@app.get("/contracts")
async def list_contracts():
    """List all uploaded contracts with metadata."""
    db = get_db_manager()
    try:
        with db.get_session() as session:
            result = session.run("""
                MATCH (c:Contract)
                OPTIONAL MATCH (c)<-[:PARTY_TO]-(p:Party)
                OPTIONAL MATCH (c)-[:HAS_CLAUSE]->(cl:Clause)
                RETURN c.id as id, 
                       c.title as title,
                       c.effective_date as effective_date,
                       c.expiration_date as expiration_date,
                       c.jurisdiction as jurisdiction,
                       count(DISTINCT p) as party_count,
                       count(DISTINCT cl) as clause_count
                ORDER BY c.id
            """)
            
            contracts = []
            for record in result:
                # Find corresponding PDF file
                pdf_path = None
                for upload_file in UPLOAD_DIR.glob(f"{record['id']}_*"):
                    if upload_file.suffix == '.pdf':
                        pdf_path = str(upload_file.name)
                        break
                
                contracts.append({
                    "id": record["id"],
                    "title": record["title"] or "Untitled Contract",
                    "effective_date": record["effective_date"],
                    "expiration_date": record["expiration_date"],
                    "jurisdiction": record["jurisdiction"],
                    "party_count": record["party_count"],
                    "clause_count": record["clause_count"],
                    "pdf_filename": pdf_path
                })
            
            return {"contracts": contracts}
    except Exception as e:
        import traceback
        traceback.print_exc()
        return {"error": str(e), "contracts": []}

@app.get("/pdf/{file_id}")
async def get_pdf(file_id: str):
    """Serve PDF file for viewing."""
    # Find the PDF file
    pdf_files = list(UPLOAD_DIR.glob(f"{file_id}_*.pdf"))
    if not pdf_files:
        raise HTTPException(status_code=404, detail="PDF file not found")
    
    return FileResponse(
        path=str(pdf_files[0]),
        media_type="application/pdf",
        filename=pdf_files[0].name
    )

@app.delete("/contracts/{contract_id}")
async def delete_contract(contract_id: str):
    """Delete a contract and all related data from Neo4j and remove the PDF file."""
    db = get_db_manager()
    try:
        # Check if contract exists
        with db.get_session() as session:
            result = session.run("MATCH (c:Contract {id: $id}) RETURN c", id=contract_id)
            if not result.single():
                raise HTTPException(status_code=404, detail="Contract not found")
            
            # Delete all nodes and relationships related to the contract
            # First delete all clauses related to the contract
            session.run("""
                MATCH (c:Contract {id: $id})-[:HAS_CLAUSE]->(cl:Clause)
                DETACH DELETE cl
            """, id=contract_id)
            
            # Then delete the contract (and its remaining relationships)
            session.run("""
                MATCH (c:Contract {id: $id})
                DETACH DELETE c
            """, id=contract_id)
            
            # Note: We don't delete parties or jurisdictions as they might be shared
            # Also, FAISS vector store doesn't support deletion without rebuilding
            # Orphaned entries in the vector store won't cause issues
        
        # Delete the PDF file
        pdf_files = list(UPLOAD_DIR.glob(f"{contract_id}_*.pdf"))
        for pdf_file in pdf_files:
            try:
                pdf_file.unlink()
            except Exception as e:
                import traceback
                traceback.print_exc()
                # Log but don't fail if file deletion fails
        
        return {"message": f"Contract {contract_id} deleted successfully"}
    except HTTPException:
        raise
    except Exception as e:
        import traceback
        traceback.print_exc()
        raise HTTPException(status_code=500, detail=f"Failed to delete contract: {str(e)}")

@app.get("/stats")
async def get_stats():
    db = get_db_manager()
    try:
        with db.get_session() as session:
            contracts = session.run("MATCH (c:Contract) RETURN count(c) as count").single()["count"]
            parties = session.run("MATCH (p:Party) RETURN count(p) as count").single()["count"]
            clauses = session.run("MATCH (cl:Clause) RETURN count(cl) as count").single()["count"]
            
        return {
            "contracts": contracts,
            "parties": parties,
            "clauses": clauses,
            "vector_store": get_vector_store().get_stats()
        }
    except Exception as e:
        return {"error": str(e)}

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
