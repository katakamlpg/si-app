# ================================= #
# 		Stage 1: Builder		    #
# ================================= #
FROM python:3.12-slim AS builder
WORKDIR /app
RUN python -m venv /opt/env
ENV PATH="/opt/env/bin:$PATH"
COPY requirements.txt .

# ======================================================================== #
# --no-cache-dir avoids caching downloaded packages to keep layers minimal #
# ======================================================================== #
RUN pip install --no-cache-dir --upgrade pip \
	&& pip install --no-cache-dir -r requirements.txt 

# ================================= #
# 		Stage 2: Production		    #
# ================================= #
FROM python:3.12-slim AS production 

# ======================================================================================= #
# PYTHONUNBUFFERED - Prints logs immediately to stdout/stderr.							  #
# PYTHONDONTWRITEBYTECODE - Prevents Python from generating .pyc bytecode files			  #
# PIP_NO_CACHE_DIR - Prevents pip from caching reducing unnecessary usage in the image    #
# ======================================================================================= #
ENV PYTHONUNBUFFERED=1 \
	PYTHONDONTWRITEBYTECODE=1 \
	PIP_NO_CACHE_DIR=1 \
	PATH="/opt/env/bin:$PATH"
WORKDIR /app

# ====================================================================== #
# Security: Create non-root system user with NO login shell (/bin/false) #
# Non-root user reduces container security risks 					   	 #
# System UID above 10000, which is a Kubernetes CIS Benchmark standard   #
# ====================================================================   #
RUN groupadd --system app \
	&& useradd --system --uid 10001 --gid app --shell /bin/false --home-dir /app app
COPY --from=builder /opt/env /opt/env
COPY app ./app
USER 10001:10001
EXPOSE 8000

# =============================================================== #
# SIGTERM allows graceful shutdown during Kubernetes pod eviction #
# =============================================================== #
STOPSIGNAL SIGTERM

# ====================================================================================== #
# --proxy-headers ensures real client IP and TLS scheme pass through the AWS ALB Ingress #
# ====================================================================================== #
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000", "--proxy-headers"]