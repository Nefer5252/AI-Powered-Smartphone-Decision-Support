import base64
import asyncio
import logging
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any

from anyio import CapacityLimiter, to_thread
from fastapi import (
    Depends,
    FastAPI,
    File,
    HTTPException,
    Query,
    UploadFile,
    WebSocket,
    WebSocketDisconnect,
)
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from dotenv import load_dotenv
from sqlalchemy.orm import Session
from src.catalog import get_active_phone
from src.database.database import get_db
from src.vision.inference import (
    DEFAULT_CLASS_NAMES as VISION_CLASS_NAMES,
    DEFAULT_MODEL_KEY,
    MODEL_REGISTRY,
    VisionInference,
)
from src.api.schemas import DetectionResponse
from src.runtime import get_settings

DEFAULT_CLASS_NAMES = list(VISION_CLASS_NAMES)
ONNX_MODEL_PATHS = {
    key: str(specification.path.relative_to(Path(__file__).resolve().parents[1]))
    for key, specification in MODEL_REGISTRY.items()
}
DEFAULT_ONNX_MODEL_KEY = DEFAULT_MODEL_KEY

logger = logging.getLogger(__name__)
load_dotenv(dotenv_path=Path(__file__).resolve().parents[1] / ".env")


def create_app() -> FastAPI:
    settings = get_settings()
    @asynccontextmanager
    async def lifespan(app: FastAPI):
        from src.database.database import get_db, init_db, run_migrations
        from src.database.seed import seed_database

        run_migrations()
        init_db()
        db_gen = get_db()
        db = next(db_gen)
        try:
            seed_database(db)
        finally:
            try:
                next(db_gen)
            except StopIteration:
                pass

        app.state.vision = VisionInference.from_settings(settings)
        app.state.inference_limiter = CapacityLimiter(settings.max_concurrent_inference)

        try:
            yield
        finally:
            app.state.vision.close()

    app = FastAPI(
        title="AI Smartphone Decision Support System",
        description="CV detection, direct weighting or AHP, TOPSIS ranking, and LLM explanation.",
        lifespan=lifespan,
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=list(settings.cors_origins),
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    artifacts_dir = Path(__file__).resolve().parents[1] / "computer_vision" / "training_artifacts"
    if artifacts_dir.is_dir():
        app.mount("/artifacts", StaticFiles(directory=str(artifacts_dir)), name="artifacts")

    from src.api.routes import router as api_router
    app.include_router(api_router)

    @app.get("/health/live")
    def liveness():
        return {"status": "ok"}

    @app.get("/health/ready")
    def readiness():
        from src.database.database import _get_engine

        database_ready = False
        try:
            with _get_engine().connect() as connection:
                connection.exec_driver_sql("SELECT 1")
            database_ready = True
        except Exception:
            logger.exception("Readiness database check failed.")
        return {
            "status": "ready" if database_ready else "not_ready",
            "database": database_ready,
            "capabilities": {
                "identification": any(app.state.vision.model_status().values()),
                "models": app.state.vision.model_status(),
            },
        }

    @app.post("/identify", include_in_schema=False, response_model=DetectionResponse)
    @app.post("/api/identify", response_model=DetectionResponse)
    async def identify_device(
        file: UploadFile = File(...),
        model: str | None = Query(
            default=None,
            description="ONNX model key: model1|model2|model3",
        ),
        db: Session = Depends(get_db),
    ) -> DetectionResponse:
        try:
            image_bytes = await file.read()
        finally:
            await file.close()
        if not image_bytes:
            raise HTTPException(status_code=400, detail="Invalid image file provided.")

        try:
            result = await to_thread.run_sync(
                app.state.vision.detect,
                image_bytes,
                model,
                limiter=app.state.inference_limiter,
            )
        except KeyError as exc:
            raise HTTPException(status_code=400, detail="Invalid model specified.") from exc
        except FileNotFoundError as exc:
            raise HTTPException(
                status_code=503,
                detail="Identification is unavailable because the selected model artifact is missing.",
            ) from exc
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        except Exception as exc:
            logger.exception("Vision inference failed.")
            raise HTTPException(status_code=500, detail="Vision inference failed.") from exc

        matched_phone_id = (
            result.model_id
            if result.model_id != "unknown_device"
            and get_active_phone(db, result.model_id) is not None
            else None
        )
        return DetectionResponse(
            detected_object="smartphone",
            model_id=result.model_id,
            matched_phone_id=matched_phone_id,
            confidence_score=round(float(result.confidence_score), 3),
            action="trigger_db_lookup" if matched_phone_id else "prompt_user_retry",
            detections=result.detections[:1],
            image_width=result.image_width,
            image_height=result.image_height,
        )

    @app.websocket("/ws/detect")
    async def ws_detect(
        websocket: WebSocket,
        model: str | None = None,
        db: Session = Depends(get_db),
    ):
        await websocket.accept()
        if (model or DEFAULT_MODEL_KEY) not in MODEL_REGISTRY:
            await websocket.send_json({"type": "error", "message": "Invalid model"})
            await websocket.close()
            return

        queue: asyncio.Queue[tuple[str, bytes | str | None]] = asyncio.Queue(maxsize=1)

        async def receive_latest_frame():
            while True:
                try:
                    msg = await websocket.receive_json()
                except WebSocketDisconnect:
                    await queue.put(("closed", None))
                    return
                except Exception:
                    if queue.full():
                        queue.get_nowait()
                    await queue.put(("error", "Malformed JSON frame"))
                    continue
                if msg.get("type") != "frame":
                    if queue.full():
                        queue.get_nowait()
                    await queue.put(("error", "Unsupported message type"))
                    continue
                data = msg.get("data")
                if not isinstance(data, str):
                    if queue.full():
                        queue.get_nowait()
                    await queue.put(("error", "Frame data is required"))
                    continue
                try:
                    image_bytes = base64.b64decode(data, validate=True)
                except ValueError:
                    if queue.full():
                        queue.get_nowait()
                    await queue.put(("error", "Frame data is not valid base64"))
                    continue
                if queue.full():
                    queue.get_nowait()
                await queue.put(("frame", image_bytes))

        receiver = asyncio.create_task(receive_latest_frame())
        try:
            while True:
                message_type, payload = await queue.get()
                if message_type == "closed":
                    break
                if message_type == "error":
                    await websocket.send_json({"type": "error", "message": payload})
                    continue
                try:
                    result = await to_thread.run_sync(
                        app.state.vision.detect,
                        payload,
                        model,
                        limiter=app.state.inference_limiter,
                    )
                except (ValueError, FileNotFoundError) as exc:
                    await websocket.send_json({"type": "error", "message": str(exc)})
                    continue

                matched_phone_id = (
                    result.model_id
                    if result.model_id != "unknown_device"
                    and get_active_phone(db, result.model_id) is not None
                    else None
                )
                await websocket.send_json({
                    "type": "detection",
                    "model_id": result.model_id,
                    "matched_phone_id": matched_phone_id,
                    "confidence_score": round(float(result.confidence_score), 3),
                    "detections": result.detections[:1],
                    "image_width": result.image_width,
                    "image_height": result.image_height,
                })
        except WebSocketDisconnect:
            pass
        finally:
            receiver.cancel()

    return app


app = create_app()
