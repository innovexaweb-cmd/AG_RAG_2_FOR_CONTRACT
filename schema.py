"""
Legal ontology schema using Pydantic models.
Defines the strict schema for Contract, Party, and Clause entities.
"""
from pydantic import BaseModel, Field
from typing import Optional, List
from enum import Enum


class PartyRole(str, Enum):
    """Enumeration of party roles in contracts."""
    PARTY_A = "Party A"
    PARTY_B = "Party B"
    VENDOR = "Vendor"
    CLIENT = "Client"
    LICENSOR = "Licensor"
    LICENSEE = "Licensee"
    BUYER = "Buyer"
    SELLER = "Seller"
    EMPLOYER = "Employer"
    EMPLOYEE = "Employee"
    OTHER = "Other"


class ClauseType(str, Enum):
    """Enumeration of clause types, with focus on Termination for CUAD dataset."""
    TERMINATION = "Termination"
    PAYMENT = "Payment"
    LIABILITY = "Liability"
    CONFIDENTIALITY = "Confidentiality"
    INTELLECTUAL_PROPERTY = "Intellectual Property"
    GOVERNING_LAW = "Governing Law"
    DISPUTE_RESOLUTION = "Dispute Resolution"
    FORCE_MAJEURE = "Force Majeure"
    OTHER = "Other"


class RiskLevel(str, Enum):
    """Risk level classification for clauses."""
    LOW = "Low"
    MEDIUM = "Medium"
    HIGH = "High"
    CRITICAL = "Critical"


class Party(BaseModel):
    """Represents a party involved in a contract."""
    name: str = Field(..., description="Full legal name of the party (e.g., 'Acme Corporation', 'Apple Inc.')")
    role: PartyRole = Field(..., description="Role of the party in the contract")
    
    class Config:
        json_schema_extra = {
            "example": {
                "name": "Acme Corporation",
                "role": "Vendor"
            }
        }


class Clause(BaseModel):
    """Represents a clause within a contract."""
    type: ClauseType = Field(..., description="Type of clause, with special focus on Termination clauses")
    text_snippet: str = Field(..., description="Relevant text excerpt from the clause (up to 500 characters)")
    risk_level: RiskLevel = Field(..., description="Risk level assessment of the clause")
    
    class Config:
        json_schema_extra = {
            "example": {
                "type": "Termination",
                "text_snippet": "Either party may terminate this agreement with 30 days written notice...",
                "risk_level": "Medium"
            }
        }


class Contract(BaseModel):
    """Represents a contract document."""
    title: Optional[str] = Field(None, description="Title or name of the contract document")
    effective_date: Optional[str] = Field(None, description="Effective date of the contract (ISO format: YYYY-MM-DD or natural language)")
    expiration_date: Optional[str] = Field(None, description="Expiration or termination date (ISO format: YYYY-MM-DD or natural language)")
    jurisdiction: Optional[str] = Field(None, description="Governing law or jurisdiction (e.g., 'California', 'New York', 'Delaware')")
    
    class Config:
        json_schema_extra = {
            "example": {
                "title": "Software License Agreement",
                "effective_date": "2024-01-15",
                "expiration_date": "2025-01-15",
                "jurisdiction": "California"
            }
        }


class ContractExtraction(BaseModel):
    """
    Container model for extracting all entities from a contract text chunk.
    This is the main schema passed to LangChain's with_structured_output.
    """
    contract: Optional[Contract] = Field(None, description="Contract-level information (dates, title, jurisdiction)")
    parties: List[Party] = Field(default_factory=list, description="List of parties mentioned in the text")
    clauses: List[Clause] = Field(default_factory=list, description="List of clauses, with special focus on Termination clauses")
    
    class Config:
        json_schema_extra = {
            "example": {
                "contract": {
                    "title": "Software License Agreement",
                    "effective_date": "2024-01-15",
                    "expiration_date": "2025-01-15",
                    "jurisdiction": "California"
                },
                "parties": [
                    {"name": "Acme Corporation", "role": "Licensor"},
                    {"name": "Tech Solutions Inc.", "role": "Licensee"}
                ],
                "clauses": [
                    {
                        "type": "Termination",
                        "text_snippet": "Either party may terminate this agreement with 30 days written notice...",
                        "risk_level": "Medium"
                    }
                ]
            }
        }
