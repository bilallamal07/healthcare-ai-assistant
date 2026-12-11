"""Pydantic schemas for Case creation, update, and output.

All input is validated here (per project security rules): title is required and
non-empty, age is bounded, gender is a closed enum.
"""
from enum import Enum
from typing import Optional

from pydantic import BaseModel, Field


class Gender(str, Enum):
    male = "male"
    female = "female"
    other = "other"
    unspecified = "unspecified"


class CaseCreate(BaseModel):
    title: str = Field(..., min_length=1, max_length=200)
    age: Optional[int] = Field(default=None, ge=0, le=120)
    gender: Gender = Gender.unspecified
    brief_history: Optional[str] = Field(default=None, max_length=5000)


class CaseUpdate(BaseModel):
    """All fields optional — only provided fields are updated (PATCH semantics)."""
    title: Optional[str] = Field(default=None, min_length=1, max_length=200)
    age: Optional[int] = Field(default=None, ge=0, le=120)
    gender: Optional[Gender] = None
    brief_history: Optional[str] = Field(default=None, max_length=5000)


class CaseOut(BaseModel):
    id: str
    title: str
    age: Optional[int]
    gender: Gender
    brief_history: Optional[str]
    created_at: str
    updated_at: str


class DocumentOut(BaseModel):
    id: str
    case_id: str
    filename: str
    content_type: Optional[str]
    size_bytes: int
    category: str  # 'document' | 'image'
    has_text: bool  # whether text was extracted (documents only)
    created_at: str


class FindingOut(BaseModel):
    id: str
    case_id: str
    document_id: Optional[str]
    title: str
    detail: Optional[str]
    confidence: str  # 'high' | 'medium' | 'low'
    is_critical: bool
    created_at: str


class AnalysisResult(BaseModel):
    document_id: str
    summary: str
    findings: list[FindingOut]


class MessageOut(BaseModel):
    id: str
    case_id: str
    role: str  # 'user' | 'assistant'
    content: str
    created_at: str


class ChatRequest(BaseModel):
    content: str = Field(..., min_length=1, max_length=8000)


class ReportOut(BaseModel):
    case_id: str
    content: str
    updated_at: str


class ReportUpdate(BaseModel):
    content: str = Field(..., max_length=100000)


class ExerciseOut(BaseModel):
    id: str
    name: str
    body_part: str
    target: str
    secondary_muscles: list[str]
    equipment: str
    steps: list[str]
    gender: str  # "unisex" for today's catalog; ready for gender-specific variants
    image_url: str  # served by the backend under /exercise-media/
    gif_url: Optional[str]  # None for image-only sources (e.g. no animation available)


class ExercisePlanOut(BaseModel):
    case_id: str
    suitable: bool  # False = model judged exercise not advisable right now
    summary: str
    target_areas: list[str]
    avoid_areas: list[str]
    count: int
    sets: int
    reps: str
    frequency_per_week: int
    precautions: list[str]
    notes: str
    exercises: list[ExerciseOut]
    updated_at: str
