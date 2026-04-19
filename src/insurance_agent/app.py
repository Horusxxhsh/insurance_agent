from __future__ import annotations

from pathlib import Path
from tempfile import NamedTemporaryFile
import logging

from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.responses import FileResponse

from insurance_agent.config import get_settings
from insurance_agent.graph.main_graph import build_main_graph
from insurance_agent.logging_utils import setup_logging
from insurance_agent.schemas import ChatRequest, ChatResponse


app = FastAPI(title="Insurance Customer Service Agent")
LOG_FILE = setup_logging()
logger = logging.getLogger(__name__)
graph = build_main_graph()
WEB_DIR = Path(__file__).resolve().parents[2] / "web"


def _resolve_response_answer(state: dict) -> str:
    final_answer = (state.get("final_answer") or "").strip()
    if final_answer:
        return final_answer
    return (state.get("answer") or "").strip()


def _persist_upload(upload: UploadFile | None) -> str | None:
    if upload is None:
        return None
    suffix = Path(upload.filename or "").suffix
    with NamedTemporaryFile(delete=False, suffix=suffix) as temp_file:
        temp_file.write(upload.file.read())
        return temp_file.name


@app.get("/")
def index() -> FileResponse:
    return FileResponse(WEB_DIR / "index.html")


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok", "log_file": str(LOG_FILE)}


@app.post("/chat", response_model=ChatResponse)
def chat(request: ChatRequest) -> ChatResponse:
    logger.info(
        "chat request received | session_id=%s | query=%s | metadata_keys=%s | file=%s | image=%s",
        request.session_id,
        request.query,
        sorted(request.metadata.keys()),
        bool(request.file_path),
        bool(request.image_path),
    )
    try:
        graph_input = {
            "query": request.query,
            "metadata": request.metadata,
            "uploaded_file_path": request.file_path,
            "uploaded_image_path": request.image_path,
            "structured_results": [],
            "unstructured_results": [],
            "planner_tasks": [],
            "structured_tasks": [],
            "unstructured_tasks": [],
            "retrieval_context": "",
            "answer": "",
            "final_answer": "",
            "hallucination_report": {},
            "error": None,
        }
        if request.history:
            graph_input["history"] = request.history
        state = graph.invoke(
            graph_input,
            config={
                "configurable": {
                    "thread_id": request.session_id,
                    "checkpoint_ns": get_settings().checkpoint_namespace,
                }
            },
        )
    except Exception as exc:
        logger.exception(
            "chat request failed | session_id=%s | query=%s",
            request.session_id,
            request.query,
        )
        raise HTTPException(status_code=500, detail=str(exc)) from exc
    response_answer = _resolve_response_answer(state)
    logger.info(
        "chat request completed | session_id=%s | intent=%s | answer_length=%s | error=%s",
        request.session_id,
        state.get("intent", "unknown"),
        len(response_answer),
        state.get("error"),
    )
    return ChatResponse(
        session_id=request.session_id,
        rewritten_query=state.get("rewritten_query", request.query),
        intent=state.get("intent", "unknown"),
        answer=response_answer,
        hallucination_report=state.get("hallucination_report"),
        retrieval_context=state.get("retrieval_context"),
        error=state.get("error"),
    )


@app.post("/chat/upload", response_model=ChatResponse)
def chat_with_upload(
    query: str = Form(...),
    session_id: str = Form(...),
    file: UploadFile | None = File(default=None),
    image: UploadFile | None = File(default=None),
) -> ChatResponse:
    logger.info(
        "upload chat request received | session_id=%s | query=%s | file_name=%s | image_name=%s",
        session_id,
        query,
        file.filename if file else None,
        image.filename if image else None,
    )
    file_path = _persist_upload(file)
    image_path = _persist_upload(image)
    return chat(
        ChatRequest(
            query=query,
            session_id=session_id,
            file_path=file_path,
            image_path=image_path,
        )
    )


def main() -> None:
    import uvicorn

    settings = get_settings()
    uvicorn.run("insurance_agent.app:app", host=settings.app_host, port=settings.app_port, reload=True)


if __name__ == "__main__":
    main()
