# Lambda container image for the CrewAI research pipeline.
#
# WHY container not zip: CrewAI + litellm + boto3 exceed the Lambda zip/layer
# size limits. The AWS base image ships the Runtime Interface Client so the
# handler works both in Lambda and locally via the RIE.
FROM public.ecr.aws/lambda/python:3.11

# Install uv for fast, reproducible dependency resolution from the lockfile.
COPY --from=ghcr.io/astral-sh/uv:latest /uv /bin/uv

# Copy dependency manifests first so Docker layer-caches the install step and
# only re-runs it when deps actually change (not on every code edit).
COPY pyproject.toml uv.lock ./

# Install deps into the Lambda task root. --system installs into the image's
# python (no venv) so the Lambda runtime finds them on the default path.
RUN uv export --frozen --no-dev --no-emit-project -o requirements.txt \
    && uv pip install --system -r requirements.txt

# Copy the application code.
COPY src/research_pipeline ${LAMBDA_TASK_ROOT}/research_pipeline

# CMD is the handler in <module>.<function> form the Lambda runtime invokes.
CMD ["research_pipeline.handler.handler"]
