from pydantic import BaseModel, HttpUrl, Field

class AnalyzeRequest(BaseModel):
    url: HttpUrl

class MeetingNotes(BaseModel):
    content: str
    decisions: list[str] = Field(default_factory=list)
    tasks: list[str] = Field(default_factory=list)
    open_questions: list[str] = Field(default_factory=list)

class AnalysisResponse(BaseModel):
    transcript: str
    notes: MeetingNotes | None = None
    message: str | None = None
