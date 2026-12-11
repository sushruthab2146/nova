import uvicorn

if __name__ == "__main__":
    print("Starting NovaBank Mobile Banking App at http://127.0.0.1:8000 ...")
    print("Swagger API Docs available at http://127.0.0.1:8000/docs")
    uvicorn.run("backend.main:app", host="127.0.0.1", port=8000, reload=True)
