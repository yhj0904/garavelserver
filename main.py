from fastapi import FastAPI
from pydantic import BaseModel

app = FastAPI(
    title="Garavel Server API",
    description="FastAPI server with Swagger documentation",
    version="1.0.0",
    docs_url="/docs",
    redoc_url="/redoc"
)


class HelloResponse(BaseModel):
    """Hello response model"""
    message: str


class GreetingResponse(BaseModel):
    """Greeting response model"""
    message: str
    name: str


@app.get("/", response_model=HelloResponse, tags=["Root"])
async def root():
    """
    Root endpoint

    Returns a simple hello world message.
    """
    return {"message": "Hello World"}


@app.get("/hello/{name}", response_model=GreetingResponse, tags=["Greetings"])
async def say_hello(name: str):
    """
    Say hello to a specific person

    Args:
        name: The name of the person to greet

    Returns:
        A personalized greeting message
    """
    return {"message": f"Hello {name}", "name": name}
