"""统一异常处理与错误响应结构"""
import logging
from fastapi import FastAPI, Request, HTTPException
from fastapi.responses import JSONResponse

logger = logging.getLogger("structura")


class AppError(Exception):
    """业务异常基类"""
    def __init__(self, code: str, message: str, detail: str = "", status_code: int = 400):
        self.code = code
        self.message = message
        self.detail = detail
        self.status_code = status_code


class PaperNotFoundError(AppError):
    def __init__(self, paper_id: int):
        super().__init__("PAPER_NOT_FOUND", f"Paper {paper_id} not found", status_code=404)


class ProjectNotFoundError(AppError):
    def __init__(self, project_id: int):
        super().__init__("PROJECT_NOT_FOUND", f"Project {project_id} not found", status_code=404)


class TaskNotFoundError(AppError):
    def __init__(self, task_id: int):
        super().__init__("TASK_NOT_FOUND", f"Task {task_id} not found", status_code=404)


class PaperParseError(AppError):
    def __init__(self, message: str, detail: str = ""):
        super().__init__("PAPER_PARSE_FAILED", message, detail, status_code=500)


class InvalidFileError(AppError):
    def __init__(self, message: str):
        super().__init__("INVALID_FILE", message, status_code=400)


def _error_response(code: str, message: str, detail: str = "", status_code: int = 400):
    return JSONResponse(
        status_code=status_code,
        content={
            "success": False,
            "error": {
                "code": code,
                "message": message,
                "detail": detail,
            }
        }
    )


def register_exception_handlers(app: FastAPI):
    @app.exception_handler(AppError)
    async def app_error_handler(request: Request, exc: AppError):
        logger.warning(f"AppError: {exc.code} - {exc.message}")
        return _error_response(exc.code, exc.message, exc.detail, exc.status_code)

    @app.exception_handler(HTTPException)
    async def http_exception_handler(request: Request, exc: HTTPException):
        return _error_response("HTTP_ERROR", str(exc.detail), "", exc.status_code)

    @app.exception_handler(Exception)
    async def unhandled_exception_handler(request: Request, exc: Exception):
        logger.exception(f"Unhandled exception: {exc}")
        return _error_response("INTERNAL_ERROR", "服务器内部错误", str(exc), 500)
