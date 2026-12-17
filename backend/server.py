"""API entry point, disabling raw access/exception logging and setup graceful shutdown timeout."""
import os
import uvicorn
from observability import configure_logging

if __name__=="__main__":
    configure_logging()
    uvicorn.run("main:app",host="0.0.0.0",port=8000,access_log=False,log_config=None,
                timeout_graceful_shutdown=int(os.getenv("GRACEFUL_SHUTDOWN_SECONDS","120")))
