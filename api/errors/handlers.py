"""
[용도]
FITI 프로젝트의 모든 에러를 중앙 집중식으로 처리하는 전역 예외 핸들러입니다.

[기능]
- FastAPI의 기본 `HTTPException`과 커스텀 예외들을 가로채어 클라이언트에게 통일된 JSON 형식으로 반환.
- 핸들링되지 않은 예외(500)에 대해서는 로깅을 남기고, 클라이언트에게는 안전한 추상 메시지를 반환(보안).
"""

import logging
from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from pydantic import BaseModel
from typing import Optional

logger = logging.getLogger("api.errors")

class ErrorResponse(BaseModel):
    error: str
    message: str
    detail: Optional[dict] = None

def register_error_handlers(app: FastAPI):
    from fastapi.exceptions import RequestValidationError
    from fastapi import HTTPException

    @app.exception_handler(HTTPException)
    async def http_exception_handler(request: Request, exc: HTTPException):
        detail = exc.detail
        
        # detail이 dict인지 단순 문자열인지 확인하여 파싱
        if isinstance(detail, dict):
            error_code = detail.get("error", "http_error")
            message = detail.get("message", str(detail))
            extra_detail = detail.get("detail", None)
        else:
            error_code = "http_error"
            message = str(detail)
            extra_detail = None

        logger.warning(f"[API] HTTP {exc.status_code} on {request.url.path} - {error_code}: {message}")
        
        return JSONResponse(
            status_code=exc.status_code,
            content=ErrorResponse(
                error=error_code,
                message=message,
                detail=extra_detail
            ).model_dump(),
        )

    @app.exception_handler(RequestValidationError)
    async def validation_exception_handler(request: Request, exc: RequestValidationError):
        # 422 에러(파라미터 검증 실패, SQLi 방어 등) 처리
        logger.warning(f"[API] Validation Error on {request.url.path}: {exc.errors()}")
        return JSONResponse(
            status_code=400, # 422 대신 통일성을 위해 400 처리
            content=ErrorResponse(
                error="invalid_input",
                message="입력값이 올바르지 않습니다.",
                detail={"errors": exc.errors()}
            ).model_dump(),
        )

    @app.exception_handler(Exception)
    async def generic_exception_handler(request: Request, exc: Exception):
        """처리되지 않은 모든 서버 내부 오류 (Graceful Degradation)"""
        logger.exception(f"[API] Unhandled System Error on {request.url.path}: {exc}")
        return JSONResponse(
            status_code=500,
            content=ErrorResponse(
                error="internal_error",
                message="서버 내부 오류가 발생했습니다. 잠시 후 다시 시도해주세요."
            ).model_dump(),
        )