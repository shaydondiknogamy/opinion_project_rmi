import os
from app.config import settings
from phoenix.otel import register
# import ssl

# Force Python to bypass all SSL and Hostname verification layers (Local Dev Only)

# def _unverified_context_wrapper(purpose=ssl.Purpose.SERVER_AUTH, *, cafile=None, capath=None, cadata=None):
#     return ssl._create_unverified_context()

# ssl._create_default_https_context = _unverified_context_wrapper  # Type checker is now happy

# --- BATCH CONTROL SETTINGS ---
# The maximum number of spans to send in a single batch (Default: 512)
os.environ["OTEL_BSP_MAX_EXPORT_BATCH_SIZE"] = "100"

# The maximum queue size of spans waiting to export before dropping them (Default: 2048)
os.environ["OTEL_BSP_MAX_QUEUE_SIZE"] = "5000"

# How often (in milliseconds) the processor attempts to flush the queue (Default: 5000)
os.environ["OTEL_BSP_SCHEDULE_DELAY"] = "2000" 

# Tell the OTLP HTTP exporter to trust your local self-signed certificate
# 1. SERVER TRUST: Explicitly tells the OTLP client to trust your self-signed cert
# os.environ["OTEL_EXPORTER_OTLP_CERTIFICATE"] = str(settings.APP_ROOT_DIR/"cert.pem")

# # 2. CLIENT IDENTITY: Handshake credentials for mTLS
# os.environ["OTEL_EXPORTER_OTLP_CLIENT_CERTIFICATE"] = str(settings.APP_ROOT_DIR/"cert.pem")
# os.environ["OTEL_EXPORTER_OTLP_CLIENT_KEY"] = str(settings.APP_ROOT_DIR/"key.pem")
# ------------------------------

# Your existing setup
os.environ["PHOENIX_PROJECT_NAME"] = settings.APP_NAME
os.environ["OPENINFERENCE_BASE64_IMAGE_MAX_LENGTH"] = "10000000"

tracer_provider = register(
    project_name=f"{settings.APP_NAME}-{settings.APP_ENV}",
    auto_instrument=True,
    batch=True,
    endpoint=settings.ARIZE_ENDPOINT,
    protocol="http/protobuf"
)