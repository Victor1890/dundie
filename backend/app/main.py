from fastapi import FastAPI

from app.routes import include_routers

app = FastAPI()
include_routers(app)

# Only dev mode
if __name__ == "__main__":
    import uvicorn

    uvicorn.run(app, host="0.0.0.0", port=8000, reload=True)
