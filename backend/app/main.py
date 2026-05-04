from fastapi import FastAPI
from fastapi import status as http_status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import RedirectResponse

from app.modules.common.exceptions import register_exception_handlers
from app.modules.common.openapi import custom_openapi
from app.routes import include_routers

app = FastAPI(
    title="CSM Speech API",
    description="REST API for Conversational Speech Model (CSM-1B) text-to-speech generation.",
    version="0.0.1",
    docs_url="/api/docs",
    openapi_url="/openapi.json",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=["*"],
)

app.openapi = lambda: custom_openapi(app)
register_exception_handlers(app)

include_routers(app)


@app.get("/", include_in_schema=False)
def redirect_to_docs():
    return RedirectResponse(
        url="/api/docs", status_code=http_status.HTTP_301_MOVED_PERMANENTLY
    )


# Only dev mode
if __name__ == "__main__":
    import uvicorn

    uvicorn.run(app, host="0.0.0.0", port=8000, reload=True)
