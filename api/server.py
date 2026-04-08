import os
from contextlib import asynccontextmanager
from datetime import datetime
from typing import Literal
from uuid import UUID

from fastapi import Depends, FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
from fastapi_clerk_auth import ClerkConfig, ClerkHTTPBearer, HTTPAuthorizationCredentials
from openai import OpenAI
from pydantic import BaseModel, ConfigDict
from sqlalchemy import select
from sqlalchemy.orm import Session

from api.database import SessionLocal, init_db
from api.email import maybe_send_consultation_saved, recipient_email_from_clerk_claims
from api.models import Consultation
from api import prompts


@asynccontextmanager
async def lifespan(_app: FastAPI):
    init_db()
    yield


app = FastAPI(lifespan=lifespan)

_cors = [
    o.strip()
    for o in os.getenv(
        "CORS_ORIGINS",
        "http://localhost:3000,http://127.0.0.1:3000",
    ).split(",")
    if o.strip()
]
app.add_middleware(
    CORSMiddleware,
    allow_origins=_cors,
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)

clerk_guard = ClerkHTTPBearer(ClerkConfig(jwks_url=os.getenv("CLERK_JWKS_URL")))

TemplateKey = Literal["visit_summary", "soap_note"]
DetailLevel = Literal["brief", "standard", "detailed"]


class Visit(BaseModel):
    patient_name: str
    date_of_visit: str
    notes: str
    template_key: TemplateKey = "visit_summary"
    detail_level: DetailLevel = "standard"


class _ConsultationBase(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    patient_name: str
    date_of_visit: str
    created_at: datetime
    template_key: str
    detail_level: str


class ConsultationListItem(_ConsultationBase):
    preview: str


class ConsultationDetail(_ConsultationBase):
    notes: str
    output_markdown: str


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def preview_from_markdown(text: str, max_len: int = 200) -> str:
    one_line = " ".join(text.split())
    return one_line if len(one_line) <= max_len else one_line[: max_len - 1] + "…"


@app.post("/api/consultation")
def consultation_summary(
    visit: Visit,
    creds: HTTPAuthorizationCredentials = Depends(clerk_guard),
):
    user_id = creds.decoded["sub"]
    client = OpenAI()
    system_content = prompts.build_system_prompt(
        visit.template_key, visit.detail_level
    )
    user_content = prompts.user_prompt_for(
        visit.patient_name,
        visit.date_of_visit,
        visit.notes,
        visit.template_key,
    )
    messages = [
        {"role": "system", "content": system_content},
        {"role": "user", "content": user_content},
    ]
    stream = client.chat.completions.create(
        model="gpt-5-nano",
        messages=messages,
        stream=True,
    )

    def event_stream():
        parts: list[str] = []
        try:
            for chunk in stream:
                choice = chunk.choices[0]
                text = choice.delta.content if choice.delta else None
                if not text:
                    continue
                parts.append(text)
                lines = text.split("\n")
                for line in lines[:-1]:
                    yield f"data: {line}\n\n"
                    yield "data:  \n"
                yield f"data: {lines[-1]}\n\n"
        except GeneratorExit:
            raise
        else:
            full_output = "".join(parts)
            if not full_output.strip():
                return
            db = SessionLocal()
            try:
                db.add(
                    Consultation(
                        clerk_user_id=user_id,
                        patient_name=visit.patient_name,
                        date_of_visit=visit.date_of_visit,
                        notes=visit.notes,
                        template_key=visit.template_key,
                        detail_level=visit.detail_level,
                        output_markdown=full_output,
                    )
                )
                db.commit()
                maybe_send_consultation_saved(
                    patient_name=visit.patient_name,
                    date_of_visit=visit.date_of_visit,
                    output_markdown=full_output,
                    to_email=recipient_email_from_clerk_claims(creds.decoded),
                )
            finally:
                db.close()

    return StreamingResponse(event_stream(), media_type="text/event-stream")


@app.get("/api/consultations", response_model=list[ConsultationListItem])
def list_consultations(
    creds: HTTPAuthorizationCredentials = Depends(clerk_guard),
    db: Session = Depends(get_db),
    limit: int = 50,
):
    uid = creds.decoded["sub"]
    rows = db.scalars(
        select(Consultation)
        .where(Consultation.clerk_user_id == uid)
        .order_by(Consultation.created_at.desc())
        .limit(min(limit, 100))
    ).all()
    return [
        ConsultationListItem(
            id=r.id,
            patient_name=r.patient_name,
            date_of_visit=r.date_of_visit,
            created_at=r.created_at,
            template_key=r.template_key,
            detail_level=r.detail_level,
            preview=preview_from_markdown(r.output_markdown),
        )
        for r in rows
    ]


@app.get("/api/consultations/{consultation_id}", response_model=ConsultationDetail)
def get_consultation(
    consultation_id: UUID,
    creds: HTTPAuthorizationCredentials = Depends(clerk_guard),
    db: Session = Depends(get_db),
):
    uid = creds.decoded["sub"]
    row = db.scalars(
        select(Consultation).where(
            Consultation.id == consultation_id,
            Consultation.clerk_user_id == uid,
        )
    ).first()
    if not row:
        raise HTTPException(status_code=404, detail="Not found")
    return ConsultationDetail.model_validate(row)


@app.get("/health")
def health():
    return {"ok": True}


def _mount_static_export() -> None:
    """Serve Next.js `out/` copy at STATIC_ROOT (default: ../static) when present."""
    root = (os.getenv("STATIC_ROOT") or "").strip()
    if not root:
        root = os.path.abspath(
            os.path.join(os.path.dirname(__file__), "..", "static")
        )
    if not os.path.isdir(root):
        return
    from starlette.staticfiles import StaticFiles

    app.mount("/", StaticFiles(directory=root, html=True), name="ui")


_mount_static_export()
